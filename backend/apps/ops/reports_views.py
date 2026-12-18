import io
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClerkOrAbove, IsTreasurerOrAdmin
from apps.accounting.models import Fund, FundTransaction
from apps.accounting.services import calculate_fund_balance
from apps.households.models import Household, Member
from apps.janaza.models import JanazaRecord
from apps.ops.utils import colombo_now, colombo_today, get_mosque_metadata
from apps.qurbani.models import QurbaniAllocation, QurbaniCampaign
from apps.sandha.models import SandhaAssessment, SandhaPayment
from apps.sms_center.models import SmsOutbox


def _excel_response(wb: Workbook, filename: str) -> HttpResponse:
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def _style_header(ws, headers: list[str]) -> None:
    ws.append(headers)
    fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    font = Font(bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font


class DashboardSummaryView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        today = colombo_today()
        hh_count = Household.objects.alive().count()
        living_members = Member.objects.alive().filter(living_status=Member.LivingStatus.ALIVE).count()
        deceased_members = Member.objects.alive().filter(living_status=Member.LivingStatus.DECEASED).count()
        zakat_hh = Household.objects.alive().filter(zakat_eligible=True).count()
        sandha_month_total = (
            SandhaPayment.objects.alive()
            .filter(payment_date__year=today.year, payment_date__month=today.month)
            .aggregate(t=Sum("total_amount"))["t"]
            or Decimal("0.00")
        )
        unpaid_assessments = SandhaAssessment.objects.alive().filter(
            status__in=[SandhaAssessment.Status.UNPAID, SandhaAssessment.Status.PARTIAL]
        ).count()
        janaza_year_count = JanazaRecord.objects.alive().filter(date_of_death__year=today.year).count()
        pending_sms = SmsOutbox.objects.alive().filter(status=SmsOutbox.Status.PENDING).count()

        funds_data = []
        if request.user.role in ("SUPER_ADMIN", "TREASURER") or request.user.is_superuser:
            for fund in Fund.objects.alive().order_by("code"):
                bal = calculate_fund_balance(fund)
                funds_data.append(
                    {
                        "code": fund.code,
                        "name": fund.name,
                        "credits": str(bal["total_credits"]),
                        "debits": str(bal["total_debits"]),
                        "balance": str(bal["balance"]),
                    }
                )

        latest_campaign = QurbaniCampaign.objects.alive().order_by("-year", "-id").first()
        qurbani_summary = None
        if latest_campaign:
            alloc_qs = latest_campaign.allocations.all()
            qurbani_summary = {
                "id": latest_campaign.id,
                "name": latest_campaign.name,
                "status": latest_campaign.status,
                "total_allocations": alloc_qs.count(),
                "claimed_count": alloc_qs.filter(is_claimed=True).count(),
            }

        return Response(
            {
                "timezone": "Asia/Colombo",
                "generated_at": colombo_now().isoformat(),
                "mosque": get_mosque_metadata(),
                "counts": {
                    "households": hh_count,
                    "living_members": living_members,
                    "deceased_members": deceased_members,
                    "zakat_eligible_households": zakat_hh,
                    "sandha_collected_this_month": str(sandha_month_total),
                    "unpaid_sandha_assessments": unpaid_assessments,
                    "janaza_this_year": janaza_year_count,
                    "pending_sms": pending_sms,
                },
                "funds": funds_data,
                "latest_qurbani": qurbani_summary,
            }
        )


class ExportHouseholdsExcelView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        wb = Workbook()
        ws = wb.active
        ws.title = "Households"
        _style_header(
            ws,
            ["Household ID", "Head Name", "Zone", "Phone", "Language", "Zakat Eligible", "Sandha Status", "Living Members"],
        )
        for hh in Household.objects.alive().order_by("household_id"):
            ws.append(
                [
                    hh.household_id,
                    hh.head_name,
                    hh.street_zone,
                    hh.phone,
                    hh.preferred_language,
                    "YES" if hh.zakat_eligible else "NO",
                    hh.sandha_status,
                    hh.living_member_count(),
                ]
            )

        ws2 = wb.create_sheet("Members")
        _style_header(
            ws2,
            ["Household ID", "Full Name", "NIC", "Relationship", "Gender", "Blood Group", "Living Status", "Phone"],
        )
        for m in Member.objects.alive().select_related("household").order_by("household__household_id", "full_name"):
            ws2.append(
                [
                    m.household.household_id,
                    m.full_name,
                    m.nic or "",
                    m.relationship,
                    m.gender,
                    m.blood_group,
                    m.living_status,
                    m.phone,
                ]
            )
        return _excel_response(wb, f"mmws_households_{colombo_today()}.xlsx")


class ExportLedgerExcelView(APIView):
    permission_classes = [IsTreasurerOrAdmin]

    def get(self, request):
        wb = Workbook()
        ws_sum = wb.active
        ws_sum.title = "Fund Summary"
        _style_header(ws_sum, ["Fund Code", "Fund Name", "Total Credits (LKR)", "Total Debits (LKR)", "Balance (LKR)"])
        for fund in Fund.objects.alive().order_by("code"):
            bal = calculate_fund_balance(fund)
            ws_sum.append(
                [fund.code, fund.name, float(bal["total_credits"]), float(bal["total_debits"]), float(bal["balance"])]
            )

        ws_tx = wb.create_sheet("Transactions")
        _style_header(
            ws_tx,
            ["TX No", "Date", "Fund", "Type", "Amount (LKR)", "DR Account", "CR Account", "Module", "Reference", "Description"],
        )
        for tx in FundTransaction.objects.select_related("fund").order_by("-transaction_date", "-id"):
            ws_tx.append(
                [
                    tx.tx_no,
                    str(tx.transaction_date),
                    tx.fund.code,
                    tx.entry_type,
                    float(tx.amount),
                    tx.debit_account,
                    tx.credit_account,
                    tx.source_module,
                    tx.reference_no,
                    tx.description,
                ]
            )
        return _excel_response(wb, f"mmws_funds_ledger_{colombo_today()}.xlsx")


class ExportQurbaniExcelView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        campaign_id = request.query_params.get("campaign")
        qs = QurbaniAllocation.objects.select_related("campaign", "household", "claimed_by").order_by(
            "-campaign__year", "household__household_id"
        )
        if campaign_id:
            qs = qs.filter(campaign_id=campaign_id)
        wb = Workbook()
        ws = wb.active
        ws.title = "Qurbani Allocations"
        _style_header(
            ws,
            ["Campaign", "Household ID", "Head Name", "Zone", "Living Members", "Zakat Bonus", "Allocated (kg)", "Claimed", "Claimed At"],
        )
        for a in qs:
            ws.append(
                [
                    a.campaign.name,
                    a.household.household_id,
                    a.household.head_name,
                    a.household.street_zone,
                    a.living_members_snapshot,
                    "YES" if a.zakat_bonus_applied else "NO",
                    float(a.allocated_weight_kg),
                    "YES" if a.is_claimed else "NO",
                    a.claimed_at.isoformat() if a.claimed_at else "",
                ]
            )
        return _excel_response(wb, f"mmws_qurbani_{colombo_today()}.xlsx")


class ExportJanazaExcelView(APIView):
    permission_classes = [IsClerkOrAbove]

    def get(self, request):
        wb = Workbook()
        ws = wb.active
        ws.title = "Janaza Registry"
        _style_header(
            ws,
            ["Case No", "Member Name", "NIC", "Household ID", "Date of Death", "Burial Ground", "Plot No", "Welfare Payout (LKR)", "Fund"],
        )
        for j in JanazaRecord.objects.alive().select_related("member", "household").order_by("-date_of_death"):
            ws.append(
                [
                    j.case_no,
                    j.member.full_name,
                    j.member.nic or "",
                    j.household.household_id,
                    str(j.date_of_death),
                    j.burial_ground,
                    j.burial_plot_no,
                    float(j.welfare_payout_amount),
                    j.welfare_fund_code,
                ]
            )
        return _excel_response(wb, f"mmws_janaza_{colombo_today()}.xlsx")


class ExportSummaryPdfView(APIView):
    permission_classes = [IsTreasurerOrAdmin]

    def get(self, request):
        meta = get_mosque_metadata()
        buf = io.BytesIO()
        pdf = canvas.Canvas(buf, pagesize=A4)
        w, h = A4

        pdf.setFillColor(colors.HexColor("#065f46"))
        pdf.rect(0, h - 32 * mm, w, 32 * mm, fill=1, stroke=0)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawString(18 * mm, h - 16 * mm, f"{meta['name']} — Executive Summary Report")
        pdf.setFont("Helvetica", 9.5)
        pdf.drawString(
            18 * mm,
            h - 24 * mm,
            f"Generated (Asia/Colombo): {colombo_now().strftime('%Y-%m-%d %H:%M:%S')}  |  Reg: {meta['reg_no']}",
        )

        y = h - 46 * mm
        pdf.setFillColor(colors.HexColor("#111827"))
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(18 * mm, y, "Mahalla Demographics")
        y -= 8 * mm
        pdf.setFont("Helvetica", 10.5)
        stats = [
            ("Active Households", Household.objects.alive().count()),
            ("Living Members", Member.objects.alive().filter(living_status=Member.LivingStatus.ALIVE).count()),
            ("Deceased Members", Member.objects.alive().filter(living_status=Member.LivingStatus.DECEASED).count()),
            ("Zakat-Eligible Households", Household.objects.alive().filter(zakat_eligible=True).count()),
            ("Janaza Records (This Year)", JanazaRecord.objects.alive().filter(date_of_death__year=colombo_today().year).count()),
        ]
        for label, val in stats:
            pdf.drawString(22 * mm, y, f"{label}:")
            pdf.drawString(95 * mm, y, str(val))
            y -= 6.5 * mm

        y -= 8 * mm
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(18 * mm, y, "Segregated Fund Balances (LKR — No Cross-Fund Transfers)")
        y -= 8 * mm
        pdf.setFont("Helvetica-Bold", 9.5)
        pdf.drawString(22 * mm, y, "Fund")
        pdf.drawRightString(110 * mm, y, "Total Credits")
        pdf.drawRightString(148 * mm, y, "Total Debits")
        pdf.drawRightString(188 * mm, y, "Net Balance")
        y -= 2 * mm
        pdf.line(20 * mm, y, 190 * mm, y)
        y -= 6 * mm
        pdf.setFont("Helvetica", 9.5)
        for fund in Fund.objects.alive().order_by("code"):
            bal = calculate_fund_balance(fund)
            pdf.drawString(22 * mm, y, f"{fund.code} — {fund.name}")
            pdf.drawRightString(110 * mm, y, f"{bal['total_credits']:,.2f}")
            pdf.drawRightString(148 * mm, y, f"{bal['total_debits']:,.2f}")
            pdf.drawRightString(188 * mm, y, f"{bal['balance']:,.2f}")
            y -= 6.5 * mm

        pdf.showPage()
        pdf.save()
        resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
        resp["Content-Disposition"] = f'inline; filename="mmws_summary_{colombo_today()}.pdf"'
        return resp
