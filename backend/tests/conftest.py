import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.households.models import Household, Member


@pytest.fixture
def seeded(db):
    call_command("seed_mmws")
    admin = User.objects.get(username="admin")
    treasurer = User.objects.create_user(
        username="treasurer",
        email="treasurer@masjid.lk",
        password="Password123!",
        role=UserRole.TREASURER,
    )
    clerk = User.objects.create_user(
        username="clerk",
        email="clerk@masjid.lk",
        password="Password123!",
        role=UserRole.OFFICE_CLERK,
    )
    return {"admin": admin, "treasurer": treasurer, "clerk": clerk}


def auth_client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def sample_households(seeded):
    admin = seeded["admin"]
    c = auth_client(admin)

    # Household 1: 2 living members, not zakat eligible (EN) -> 1.0 kg
    hh1 = c.post(
        "/api/households/",
        {
            "head_name": "Ahmed Farook",
            "address": "12 Temple Road, Colombo 12",
            "street_zone": "Zone A",
            "phone": "0771112222",
            "preferred_language": "EN",
            "sandha_status": "STANDARD",
        },
        format="json",
    ).data
    c.post(
        "/api/households/members/",
        {
            "household": hh1["id"],
            "full_name": "Ahmed Farook",
            "nic": "88123-4567 v",
            "relationship": "HEAD",
            "blood_group": "O+",
        },
        format="json",
    )
    c.post(
        "/api/households/members/",
        {
            "household": hh1["id"],
            "full_name": "Fathima Farook",
            "nic": "199012345678",
            "relationship": "SPOUSE",
            "gender": "FEMALE",
            "blood_group": "A+",
        },
        format="json",
    )

    # Household 2: 4 living members, zakat eligible (SI) -> 1.5 + 0.5 = 2.0 kg
    hh2 = c.post(
        "/api/households/",
        {
            "head_name": "Mohamed Ismail",
            "address": "44 Main Street, Colombo 12",
            "street_zone": "Zone B",
            "phone": "0773334444",
            "preferred_language": "SI",
            "sandha_status": "STANDARD",
        },
        format="json",
    ).data
    c.post(f"/api/households/{hh2['id']}/approve-zakat/", {"eligible": True}, format="json")
    for idx in range(4):
        c.post(
            "/api/households/members/",
            {
                "household": hh2["id"],
                "full_name": f"Ismail Member {idx + 1}",
                "relationship": "HEAD" if idx == 0 else "DEPENDENT",
            },
            format="json",
        )

    # Household 3: 7 living members, custom Sandha fee (TA) -> 2.0 kg
    hh3 = c.post(
        "/api/households/",
        {
            "head_name": "Abdul Rahman",
            "address": "8 Market Lane, Colombo 12",
            "street_zone": "Zone C",
            "phone": "0775556666",
            "preferred_language": "TA",
            "sandha_status": "CUSTOM",
            "custom_sandha_fee": "2500.00",
        },
        format="json",
    ).data
    for idx in range(7):
        c.post(
            "/api/households/members/",
            {
                "household": hh3["id"],
                "full_name": f"Rahman Member {idx + 1}",
                "relationship": "HEAD" if idx == 0 else "DEPENDENT",
            },
            format="json",
        )

    return {
        "hh1": Household.objects.get(pk=hh1["id"]),
        "hh2": Household.objects.get(pk=hh2["id"]),
        "hh3": Household.objects.get(pk=hh3["id"]),
        "hh1_member": Member.objects.filter(household_id=hh1["id"]).first(),
    }
