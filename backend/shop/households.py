import re
import secrets

from django.db import IntegrityError, transaction
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Household, Membership

# no 0/O or 1/I, so a code read out loud or copied from a screenshot is hard to get wrong
ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
MAX_MEMBERS = 10  # including the creator


def new_code():
    while True:
        code = ''.join(secrets.choice(ALPHABET) for _ in range(8))
        if not Household.objects.filter(invite_code=code).exists():
            return code


def normalize_code(text):
    return re.sub(r'[^A-Za-z0-9]', '', str(text or '')).upper()


def household_of(user):
    """The household this person is in (as creator or member), or None."""
    owned = Household.objects.filter(owner=user).first()
    if owned:
        return owned
    membership = Membership.objects.select_related('household').filter(user=user).first()
    return membership.household if membership else None


def data_owner(user):
    """
    Whose records this person reads and writes. Members share the household creator's
    records; everyone else just has their own.
    """
    membership = Membership.objects.select_related('household__owner').filter(user=user).first()
    return membership.household.owner if membership else user


def household_out(household, user):
    members = [{
        'id': household.owner_id,
        'username': household.owner.username,
        'is_owner': True,
    }]
    for m in household.memberships.select_related('user').order_by('joined_at'):
        members.append({'id': m.user_id, 'username': m.user.username, 'is_owner': False})
    return {
        'id': household.id,
        'name': household.name,
        'invite_code': household.invite_code,
        'is_owner': household.owner_id == user.id,
        'members': members,
    }


def bad(message, status=400):
    return Response({'detail': message}, status=status)


class HouseholdBase(APIView):
    # slows down anyone guessing invite codes
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class HouseholdView(HouseholdBase):
    def get(self, request):
        household = household_of(request.user)
        return Response({'household': household_out(household, request.user) if household else None})

    def post(self, request):  # create
        name = str(request.data.get('name', '')).strip()
        if not 1 <= len(name) <= 80:
            return bad('Give your household a name (up to 80 characters).')
        if household_of(request.user):
            return bad('You are already in a household.')
        for _ in range(5):  # a clash on the random code is very unlikely; just try again
            try:
                with transaction.atomic():
                    household = Household.objects.create(
                        name=name, owner=request.user, invite_code=new_code())
                return Response({'household': household_out(household, request.user)}, status=201)
            except IntegrityError:
                continue
        return bad('Could not create the household. Please try again.', 500)

    def delete(self, request):  # the creator dissolves it
        household = Household.objects.filter(owner=request.user).first()
        if household is None:
            return bad('Only the person who created the household can dissolve it.', 403)
        household.delete()  # members go back to their own data; the shared data stays with you
        return Response({'ok': True})


class JoinView(HouseholdBase):
    def post(self, request):
        code = normalize_code(request.data.get('code'))
        if household_of(request.user):
            return bad('Leave your current household before joining another.')
        household = Household.objects.select_related('owner').filter(invite_code=code).first()
        if household is None:
            return bad('No household has that code. Check it and try again.', 404)
        with transaction.atomic():
            if household.memberships.count() + 1 >= MAX_MEMBERS:
                return bad(f'That household is full ({MAX_MEMBERS} people).')
            Membership.objects.create(user=request.user, household=household)
        return Response({'household': household_out(household, request.user)})


class LeaveView(HouseholdBase):
    def post(self, request):
        membership = Membership.objects.filter(user=request.user).first()
        if membership is None:
            if Household.objects.filter(owner=request.user).exists():
                return bad('You created this household, so you cannot leave it. Dissolve it instead.')
            return bad('You are not in a household.')
        membership.delete()
        return Response({'ok': True})


class CodeView(HouseholdBase):
    def post(self, request):  # a new code, so an old or leaked one stops working
        household = Household.objects.filter(owner=request.user).first()
        if household is None:
            return bad('Only the person who created the household can do that.', 403)
        household.invite_code = new_code()
        household.save(update_fields=['invite_code'])
        return Response({'household': household_out(household, request.user)})


class RemoveMemberView(HouseholdBase):
    def post(self, request):
        household = Household.objects.filter(owner=request.user).first()
        if household is None:
            return bad('Only the person who created the household can do that.', 403)
        removed, _ = household.memberships.filter(user_id=request.data.get('user_id')).delete()
        if not removed:
            return bad('That person is not in your household.', 404)
        return Response({'household': household_out(household, request.user)})
