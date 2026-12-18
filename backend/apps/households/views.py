from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClerkOrAbove, IsSuperAdmin
from apps.households.models import Certificate, Household, Member
from apps.households.serializers import (
    CertificateSerializer,
    HouseholdListSerializer,
    HouseholdSerializer,
    MemberSerializer,
)
from apps.households.services import (
    approve_zakat_eligibility,
    create_household,
    create_member,
    issue_certificate,
    render_certificate_pdf,
    update_household,
    update_member,
)
from apps.ops.services import get_client_ip, log_audit
from apps.ops.utils import generate_qr_data_uri, get_mosque_metadata


class HouseholdViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClerkOrAbove]
    filterset_fields = ["street_zone", "zakat_eligible", "sandha_status", "preferred_language"]
    search_fields = ["household_id", "head_name", "phone", "street_zone", "address", "members__nic", "members__full_name"]
    ordering_fields = ["household_id", "head_name", "street_zone", "created_at"]

    def get_queryset(self):
        return (
            Household.objects.alive()
            .annotate(
                living_member_count=Count(
                    "members",
                    filter=Q(members__is_deleted=False, members__living_status=Member.LivingStatus.ALIVE),
                    distinct=True,
                ),
                total_member_count=Count(
                    "members",
                    filter=Q(members__is_deleted=False),
                    distinct=True,
                ),
            )
            .prefetch_related("members")
            .order_by("household_id")
            .distinct()
        )

    def get_serializer_class(self):
        if self.action == "list":
            return HouseholdListSerializer
        return HouseholdSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            hh = create_household(
                data=dict(serializer.validated_data),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(HouseholdSerializer(hh).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            hh = update_household(
                household=instance,
                data=dict(serializer.validated_data),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(HouseholdSerializer(hh).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.soft_delete()
        log_audit(
            user=request.user,
            action="HOUSEHOLD_SOFT_DELETED",
            entity_type="Household",
            entity_id=instance.household_id,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[IsSuperAdmin], url_path="approve-zakat")
    def approve_zakat(self, request, pk=None):
        hh = self.get_object()
        eligible = bool(request.data.get("eligible", True))
        hh = approve_zakat_eligibility(
            household=hh,
            eligible=eligible,
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(HouseholdSerializer(hh).data)

    @action(detail=True, methods=["get"], url_path="id-card")
    def id_card(self, request, pk=None):
        hh = self.get_object()
        living_count = (
            hh.living_member_count
            if isinstance(hh.living_member_count, int)
            else hh.living_member_count()
        )
        return Response(
            {
                "mosque": get_mosque_metadata(),
                "household_id": hh.household_id,
                "head_name": hh.head_name,
                "address": hh.address,
                "street_zone": hh.street_zone,
                "phone": hh.phone,
                "zakat_eligible": hh.zakat_eligible,
                "sandha_status": hh.sandha_status,
                "living_member_count": living_count,
                "qr_payload": hh.qr_payload,
                "qr_data_uri": generate_qr_data_uri(hh.qr_payload),
            }
        )

    @action(detail=False, methods=["get"], url_path="zones")
    def zones(self, request):
        zones = (
            Household.objects.alive()
            .values_list("street_zone", flat=True)
            .distinct()
            .order_by("street_zone")
        )
        return Response(list(zones))


class MemberViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = MemberSerializer
    filterset_fields = ["household", "living_status", "blood_group", "gender", "relationship"]
    search_fields = ["full_name", "nic", "phone", "household__household_id", "household__head_name"]
    ordering_fields = ["full_name", "created_at", "living_status"]

    def get_queryset(self):
        return Member.objects.alive().select_related("household").order_by("household__household_id", "full_name")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            member = create_member(
                data=dict(serializer.validated_data),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(MemberSerializer(member).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            member = update_member(
                member=instance,
                data=dict(serializer.validated_data),
                actor=request.user,
                ip_address=get_client_ip(request),
            )
        except DjangoValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(MemberSerializer(member).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.soft_delete()
        log_audit(
            user=request.user,
            action="MEMBER_SOFT_DELETED",
            entity_type="Member",
            entity_id=instance.pk,
            ip_address=get_client_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CertificateViewSet(viewsets.ModelViewSet):
    permission_classes = [IsClerkOrAbove]
    serializer_class = CertificateSerializer
    filterset_fields = ["certificate_type", "household", "member"]
    search_fields = ["certificate_no", "member__full_name", "member__nic", "household__household_id"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            Certificate.objects.alive()
            .select_related("household", "member", "issued_by")
            .order_by("-issued_date", "-id")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cert = issue_certificate(
            certificate_type=serializer.validated_data["certificate_type"],
            member=serializer.validated_data["member"],
            purpose=serializer.validated_data.get("purpose", ""),
            remarks=serializer.validated_data.get("remarks", ""),
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(CertificateSerializer(cert).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="pdf")
    def download_pdf(self, request, pk=None):
        cert = self.get_object()
        pdf_bytes = render_certificate_pdf(cert)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{cert.certificate_no}.pdf"'
        return response


class CertificateVerifyView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, certificate_no: str):
        cert = (
            Certificate.objects.alive()
            .select_related("household", "member")
            .filter(certificate_no=certificate_no)
            .first()
        )
        if not cert:
            return Response({"valid": False, "detail": "Certificate not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {
                "valid": True,
                "certificate_no": cert.certificate_no,
                "certificate_type": cert.get_certificate_type_display(),
                "member_name": cert.member.full_name,
                "household_id": cert.household.household_id,
                "issued_date": str(cert.issued_date),
                "mosque": get_mosque_metadata()["name"],
            }
        )
