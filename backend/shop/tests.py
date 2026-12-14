from datetime import timedelta

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from .households import data_owner, household_of
from .models import (
    Category, Household, Membership, PantryItem, Product, Tombstone, Trip, TripItem,
)


class SyncPullTests(TestCase):
    def test_pull_returns_only_current_users_tombstones(self):
        user_model = get_user_model()
        owner = user_model.objects.create_user(username='owner', password='test')
        other = user_model.objects.create_user(username='other', password='test')
        Tombstone.objects.create(
            owner=owner, table='products',
            client_id='11111111-1111-1111-1111-111111111111',
        )
        Tombstone.objects.create(
            owner=other, table='products',
            client_id='22222222-2222-2222-2222-222222222222',
        )

        client = APIClient()
        client.force_authenticate(user=owner)
        response = client.get('/api/sync/pull/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data['deleted'],
            [{'table': 'products', 'id': '11111111-1111-1111-1111-111111111111'}],
        )


class ProfileTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='grocery-user',
            password='Original-Passphrase-907!',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_profile_update_changes_username_and_password(self):
        response = self.client.patch(
            '/api/auth/profile/',
            {
                'username': 'new-grocery-user',
                'current_password': 'Original-Passphrase-907!',
                'new_password': 'Fresh-Passphrase-841!',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'new-grocery-user')
        self.assertTrue(self.user.check_password('Fresh-Passphrase-841!'))

    def test_profile_update_rejects_wrong_current_password(self):
        response = self.client.patch(
            '/api/auth/profile/',
            {
                'username': 'another-name',
                'current_password': 'incorrect',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'grocery-user')


class CheckedItemSyncTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='cart-owner', password='test-password',
        )
        category = Category.objects.create(owner=self.user, name='Fruit')
        product = Product.objects.create(
            owner=self.user, category=category, name='Apple', unit='piece',
            current_price='1.25',
        )
        trip = Trip.objects.create(owner=self.user)
        self.item = TripItem.objects.create(
            owner=self.user, trip=trip, product=product,
            product_name=product.name, product_unit=product.unit,
            quantity='2', price_paid='1.25',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_sync_pull_includes_checked_state_and_product_snapshot(self):
        self.item.is_checked = True
        self.item.save()

        response = self.client.get('/api/sync/pull/')

        self.assertEqual(response.status_code, 200)
        item = response.data['changes']['tripItems'][0]
        self.assertEqual(item['id'], str(self.item.client_id))
        self.assertTrue(item['is_checked'])
        self.assertEqual(item['product_name'], 'Apple')
        self.assertEqual(item['product_unit'], 'piece')

    def test_sync_push_updates_checked_state(self):
        response = self.client.post(
            '/api/sync/push/',
            {
                'upserts': {
                    'tripItems': [{
                        'id': str(self.item.client_id),
                        'trip_id': str(self.item.trip.client_id),
                        'product_id': str(self.item.product.client_id),
                        'quantity': '2',
                        'price_paid': '1.25',
                        'is_checked': True,
                        'created_at': self.item.created_at.isoformat(),
                        'updated_at': (
                            timezone.now() + timedelta(minutes=1)
                        ).isoformat(),
                    }],
                },
                'deletes': [],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_checked)

    def test_sync_push_accepts_legacy_bought_state(self):
        response = self.client.post(
            '/api/sync/push/',
            {
                'upserts': {
                    'tripItems': [{
                        'id': str(self.item.client_id),
                        'trip_id': str(self.item.trip.client_id),
                        'product_id': str(self.item.product.client_id),
                        'quantity': '2',
                        'price_paid': '1.25',
                        'is_bought': True,
                        'created_at': self.item.created_at.isoformat(),
                        'updated_at': (
                            timezone.now() + timedelta(minutes=1)
                        ).isoformat(),
                    }],
                },
                'deletes': [],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_checked)
        self.assertEqual(self.item.product_name, 'Apple')
        self.assertEqual(self.item.product_unit, 'piece')

    def test_sync_deleting_product_keeps_trip_item_snapshot(self):
        response = self.client.post(
            '/api/sync/push/',
            {
                'upserts': {},
                'deletes': [{
                    'table': 'products',
                    'id': str(self.item.product.client_id),
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(pk=self.item.product_id).exists())
        self.item.refresh_from_db()
        self.assertIsNone(self.item.product)
        self.assertEqual(self.item.product_name, 'Apple')
        self.assertEqual(self.item.product_unit, 'piece')

    def test_sync_deletes_trip_items_before_trip_and_keeps_products(self):
        trip = self.item.trip
        product = self.item.product

        response = self.client.post(
            '/api/sync/push/',
            {
                'upserts': {},
                'deletes': [
                    {'table': 'tripItems', 'id': str(self.item.client_id)},
                    {'table': 'trips', 'id': str(trip.client_id)},
                ],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Trip.objects.filter(pk=trip.pk).exists())
        self.assertFalse(TripItem.objects.filter(pk=self.item.pk).exists())
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())


class BarcodeSyncTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='scanner', password='test-password',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _push_product(self, cid, barcode):
        return self.client.post(
            '/api/sync/push/',
            {
                'upserts': {
                    'products': [{
                        'id': cid, 'name': 'Milk', 'unit': 'carton',
                        'category_id': None, 'default_quantity': '1',
                        'current_price': '950', 'barcode': barcode,
                        'updated_at': timezone.now().isoformat(),
                    }],
                },
                'deletes': [],
            },
            format='json',
        )

    def test_push_saves_the_barcode(self):
        cid = '33333333-3333-3333-3333-333333333333'
        self.assertEqual(self._push_product(cid, ' 5449000000996 ').status_code, 200)
        self.assertEqual(Product.objects.get(client_id=cid).barcode, '5449000000996')

    def test_pull_returns_the_barcode(self):
        Product.objects.create(
            owner=self.user, name='Milk', unit='carton',
            current_price='950', barcode='5449000000996',
        )
        response = self.client.get('/api/sync/pull/')
        self.assertEqual(response.data['changes']['products'][0]['barcode'], '5449000000996')

    def test_a_missing_barcode_is_stored_as_empty(self):
        cid = '44444444-4444-4444-4444-444444444444'
        self.assertEqual(self._push_product(cid, None).status_code, 200)
        self.assertEqual(Product.objects.get(client_id=cid).barcode, '')


class PantrySyncTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='cook', password='test-password',
        )
        self.product = Product.objects.create(
            owner=self.user, name='Rice', unit='bag', current_price='5000',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _push(self, quantity, low_at, cid='55555555-5555-5555-5555-555555555555'):
        return self.client.post(
            '/api/sync/push/',
            {
                'upserts': {
                    'pantry': [{
                        'id': cid, 'product_id': str(self.product.client_id),
                        'quantity': quantity, 'low_at': low_at,
                        'updated_at': timezone.now().isoformat(),
                    }],
                },
                'deletes': [],
            },
            format='json',
        )

    def test_push_creates_a_pantry_entry(self):
        self.assertEqual(self._push('3', '1').status_code, 200)
        entry = PantryItem.objects.get()
        self.assertEqual(entry.owner, self.user)
        self.assertEqual(entry.product, self.product)
        self.assertEqual(str(entry.quantity), '3.00')

    def test_negative_amounts_are_rejected(self):
        response = self._push('-1', '1')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PantryItem.objects.exists())

    def test_pull_returns_only_my_pantry(self):
        PantryItem.objects.create(owner=self.user, product=self.product, quantity='2')
        stranger = get_user_model().objects.create_user(
            username='stranger', password='test-password',
        )
        other_product = Product.objects.create(
            owner=stranger, name='Beans', unit='kg', current_price='1000',
        )
        PantryItem.objects.create(owner=stranger, product=other_product, quantity='9')

        response = self.client.get('/api/sync/pull/')
        rows = response.data['changes']['pantry']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['product_id'], str(self.product.client_id))

    def test_deleting_a_product_removes_its_pantry_entry(self):
        PantryItem.objects.create(owner=self.user, product=self.product, quantity='2')
        response = self.client.post(
            '/api/sync/push/',
            {
                'upserts': {},
                'deletes': [{'table': 'products', 'id': str(self.product.client_id)}],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(PantryItem.objects.exists())


class ProductDeleteKeepsHistoryTests(TestCase):
    def test_trip_item_survives_with_its_snapshot_when_the_product_is_deleted(self):
        user = get_user_model().objects.create_user(
            username='keeper', password='test-password',
        )
        product = Product.objects.create(
            owner=user, name='Tomatoes', unit='basket', current_price='2000',
        )
        trip = Trip.objects.create(owner=user, is_completed=True)
        item = TripItem.objects.create(
            owner=user, trip=trip, product=product,
            product_name='Tomatoes', product_unit='basket',
            quantity='2', price_paid='2000',
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            '/api/sync/push/',
            {
                'upserts': {},
                'deletes': [{'table': 'products', 'id': str(product.client_id)}],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertIsNone(item.product)
        self.assertEqual(item.product_name, 'Tomatoes')
        self.assertTrue(Tombstone.objects.filter(table='products', owner=user).exists())


def make_user(name):
    return get_user_model().objects.create_user(username=name, password='test-password')


def api_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class HouseholdTests(TestCase):
    def setUp(self):
        self.owner = make_user('amara')
        self.member = make_user('chidi')
        self.owner_api = api_for(self.owner)
        self.member_api = api_for(self.member)

    def _create(self, name='The Okafors'):
        return self.owner_api.post('/api/household/', {'name': name}, format='json')

    def test_creating_a_household_gives_an_invite_code(self):
        response = self._create()
        self.assertEqual(response.status_code, 201)
        household = response.data['household']
        self.assertEqual(household['name'], 'The Okafors')
        self.assertEqual(len(household['invite_code']), 8)
        self.assertTrue(household['is_owner'])
        self.assertEqual(household_of(self.owner).owner, self.owner)

    def test_a_name_is_required(self):
        self.assertEqual(self._create('   ').status_code, 400)

    def test_you_cannot_create_two_households(self):
        self._create()
        self.assertEqual(self._create('Another').status_code, 400)

    def test_someone_can_join_with_the_code_however_it_is_typed(self):
        code = self._create().data['household']['invite_code']
        typed = f'{code[:4]}-{code[4:]}'.lower()
        response = self.member_api.post('/api/household/join/', {'code': typed}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data_owner(self.member), self.owner)
        names = [m['username'] for m in response.data['household']['members']]
        self.assertEqual(names, ['amara', 'chidi'])

    def test_a_wrong_code_is_rejected(self):
        self._create()
        response = self.member_api.post('/api/household/join/', {'code': 'ZZZZZZZZ'}, format='json')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(data_owner(self.member), self.member)

    def test_you_cannot_join_while_already_in_a_household(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        other = make_user('ife')
        other_api = api_for(other)
        other_api.post('/api/household/', {'name': 'Ife house'}, format='json')
        again = self.member_api.post(
            '/api/household/join/',
            {'code': Household.objects.get(owner=other).invite_code},
            format='json',
        )
        self.assertEqual(again.status_code, 400)

    def test_a_full_household_refuses_new_members(self):
        code = self._create().data['household']['invite_code']
        household = Household.objects.get(owner=self.owner)
        for i in range(9):
            Membership.objects.create(user=make_user(f'filler{i}'), household=household)
        response = self.member_api.post('/api/household/join/', {'code': code}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_a_member_can_leave_and_gets_their_own_data_back(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        response = self.member_api.post('/api/household/leave/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data_owner(self.member), self.member)

    def test_the_creator_cannot_leave_only_dissolve(self):
        self._create()
        self.assertEqual(self.owner_api.post('/api/household/leave/').status_code, 400)

    def test_dissolving_frees_every_member_and_keeps_the_shared_data(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        Product.objects.create(owner=self.owner, name='Rice', unit='bag', current_price='5000')

        self.assertEqual(self.owner_api.delete('/api/household/').status_code, 200)

        self.assertFalse(Household.objects.exists())
        self.assertEqual(data_owner(self.member), self.member)
        self.assertTrue(Product.objects.filter(owner=self.owner, name='Rice').exists())

    def test_only_the_creator_can_dissolve(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        self.assertEqual(self.member_api.delete('/api/household/').status_code, 403)
        self.assertTrue(Household.objects.exists())

    def test_a_new_code_makes_the_old_one_useless(self):
        old = self._create().data['household']['invite_code']
        new = self.owner_api.post('/api/household/code/').data['household']['invite_code']
        self.assertNotEqual(old, new)
        response = self.member_api.post('/api/household/join/', {'code': old}, format='json')
        self.assertEqual(response.status_code, 404)

    def test_the_creator_can_remove_a_member(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        response = self.owner_api.post(
            '/api/household/remove/', {'user_id': self.member.id}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data_owner(self.member), self.member)

    def test_a_member_cannot_remove_anyone_or_change_the_code(self):
        code = self._create().data['household']['invite_code']
        self.member_api.post('/api/household/join/', {'code': code}, format='json')
        self.assertEqual(self.member_api.post('/api/household/code/').status_code, 403)
        self.assertEqual(
            self.member_api.post('/api/household/remove/', {'user_id': self.owner.id}, format='json').status_code,
            403,
        )

    def test_status_is_empty_when_you_are_in_no_household(self):
        response = self.member_api.get('/api/household/')
        self.assertIsNone(response.data['household'])


class SharedDataSyncTests(TestCase):
    def setUp(self):
        self.owner = make_user('amara')
        self.member = make_user('chidi')
        household = Household.objects.create(name='Home', owner=self.owner, invite_code='ABCD2345')
        Membership.objects.create(user=self.member, household=household)
        self.owner_api = api_for(self.owner)
        self.member_api = api_for(self.member)
        self.scope = str(self.owner.pk)

    def _push(self, api, upserts, scope):
        extra = {} if scope is None else {'HTTP_X_DATA_SCOPE': scope}
        return api.post(
            '/api/sync/push/', {'upserts': upserts, 'deletes': []}, format='json', **extra)

    def test_a_member_sees_the_creators_shelf(self):
        Product.objects.create(owner=self.owner, name='Rice', unit='bag', current_price='5000')
        response = self.member_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE=self.scope)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([p['name'] for p in response.data['changes']['products']], ['Rice'])
        self.assertEqual(response.data['scope'], self.scope)

    def test_what_a_member_saves_is_visible_to_the_creator(self):
        cid = '66666666-6666-6666-6666-666666666666'
        response = self._push(self.member_api, {'categories': [{
            'id': cid, 'name': 'Dairy', 'updated_at': timezone.now().isoformat(),
        }]}, self.scope)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Category.objects.get(client_id=cid).owner, self.owner)
        seen = self.owner_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE=self.scope)
        self.assertEqual([c['name'] for c in seen.data['changes']['categories']], ['Dairy'])

    def test_a_device_still_holding_personal_data_is_turned_away(self):
        stale = str(self.member.pk)
        self.assertEqual(self.member_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE=stale).status_code, 409)
        pushed = self._push(self.member_api, {'categories': [{
            'id': '77777777-7777-7777-7777-777777777777', 'name': 'Stale',
            'updated_at': timezone.now().isoformat(),
        }]}, stale)
        self.assertEqual(pushed.status_code, 409)
        self.assertFalse(Category.objects.exists())

    def test_an_older_app_with_no_header_counts_as_personal(self):
        self.assertEqual(self.member_api.get('/api/sync/pull/').status_code, 409)
        loner = make_user('ife')
        self.assertEqual(api_for(loner).get('/api/sync/pull/').status_code, 200)

    def test_an_empty_device_can_ask_which_data_it_should_hold(self):
        response = self.member_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE='unset')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['scope'], self.scope)

    def test_a_removed_member_is_turned_away_from_the_old_data(self):
        Membership.objects.filter(user=self.member).delete()
        response = self.member_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE=self.scope)
        self.assertEqual(response.status_code, 409)
        mine = self.member_api.get('/api/sync/pull/', HTTP_X_DATA_SCOPE=str(self.member.pk))
        self.assertEqual(mine.status_code, 200)

    def test_households_cannot_see_each_other(self):
        Product.objects.create(owner=self.owner, name='Rice', unit='bag', current_price='5000')
        stranger = make_user('stranger')
        response = api_for(stranger).get('/api/sync/pull/', HTTP_X_DATA_SCOPE=str(stranger.pk))
        self.assertEqual(response.data['changes']['products'], [])


class SharedDataConflictTests(TestCase):
    """Things that go wrong when several people edit the same shelf."""

    def setUp(self):
        self.user = make_user('amara')
        self.api = api_for(self.user)

    def _push(self, upserts):
        return self.api.post(
            '/api/sync/push/', {'upserts': upserts, 'deletes': []}, format='json')

    def test_two_categories_with_the_same_name_do_not_block_sync(self):
        now = timezone.now().isoformat()
        response = self._push({'categories': [
            {'id': '88888888-8888-8888-8888-888888888888', 'name': 'Dairy', 'updated_at': now},
            {'id': '99999999-9999-9999-9999-999999999999', 'name': 'Dairy', 'updated_at': now},
        ]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Category.objects.filter(name='Dairy').count(), 2)

    def test_a_record_for_something_someone_deleted_is_skipped_not_fatal(self):
        now = timezone.now().isoformat()
        response = self._push({'priceHistory': [{
            'id': 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'product_id': 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
            'store_id': None, 'price': '100', 'recorded_at': now, 'updated_at': now,
        }]})
        self.assertEqual(response.status_code, 200)

    def test_an_item_added_to_a_trip_someone_else_deleted_is_skipped_not_fatal(self):
        now = timezone.now().isoformat()
        response = self._push({'tripItems': [{
            'id': 'cccccccc-cccc-cccc-cccc-cccccccccccc',
            'trip_id': 'dddddddd-dddd-dddd-dddd-dddddddddddd',
            'product_id': None, 'product_name': 'Rice', 'product_unit': 'bag',
            'quantity': '1', 'price_paid': '5000', 'is_checked': False,
            'created_at': now, 'updated_at': now,
        }]})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(TripItem.objects.exists())
