from io import StringIO

from django.contrib import admin
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelAdminTests(TestCase):
	def setUp(self):
		self.device = Device.objects.create(
			device_id='NP-TEST-01',
			device_name='Test edge router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='10.1.0.1',
			location='Chennai',
		)

	def test_status_defaults_to_online(self):
		self.assertEqual(self.device.status, Device.Status.ONLINE)

	def test_device_id_is_unique(self):
		with self.assertRaises(IntegrityError), transaction.atomic():
			Device.objects.create(
				device_id=self.device.device_id,
				device_name='Duplicate',
				device_type=Device.DeviceType.ROUTER,
				ip_address='10.1.0.2',
				location='Chennai',
			)

	def test_string_representation(self):
		self.assertEqual(str(self.device), 'NP-TEST-01 - Test edge router')

	def test_device_is_registered_with_expected_admin_controls(self):
		self.assertTrue(admin.site.is_registered(Device))
		self.assertEqual(DeviceAdmin.list_display, ('device_id', 'device_name', 'device_type', 'ip_address', 'status', 'location'))
		self.assertEqual(DeviceAdmin.search_fields, ('device_id', 'device_name', 'ip_address'))
		self.assertEqual(DeviceAdmin.list_filter, ('device_type', 'status'))
		self.assertEqual(DeviceAdmin.ordering, ('device_id',))


class DeviceViewsTests(TestCase):
	def add_device(self, device_id, name, device_type, status, location, ip_address):
		return Device.objects.create(
			device_id=device_id,
			device_name=name,
			device_type=device_type,
			status=status,
			location=location,
			ip_address=ip_address,
		)

	def test_dashboard_counts_and_add_link(self):
		self.add_device('NP-01', 'Chennai router', Device.DeviceType.ROUTER, Device.Status.ONLINE, 'Chennai', '10.0.0.1')
		self.add_device('NP-02', 'Mumbai server', Device.DeviceType.SERVER, Device.Status.OFFLINE, 'Mumbai', '10.0.0.2')
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['totals'], {'total': 2, 'locations': 2, 'online': 1, 'offline': 1})
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_empty_dashboard_and_inventory_state(self):
		dashboard = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(dashboard.context['totals'], {'total': 0, 'locations': 0, 'online': 0, 'offline': 0})
		response = self.client.get(reverse('devices:device_list'))
		self.assertContains(response, 'No devices found')
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_inventory_lists_devices(self):
		device = self.add_device('NP-03', 'Bengaluru switch', Device.DeviceType.SWITCH, Device.Status.ONLINE, 'Bengaluru', '10.0.0.3')
		response = self.client.get(reverse('devices:device_list'))
		self.assertContains(response, device.device_id)
		self.assertContains(response, device.device_name)

	def test_search_matches_name_id_ip_or_location(self):
		self.add_device('NP-04', 'Core switch', Device.DeviceType.SWITCH, Device.Status.ONLINE, 'Hyderabad', '10.0.0.4')
		self.add_device('NP-05', 'Compute host', Device.DeviceType.SERVER, Device.Status.OFFLINE, 'Mumbai', '10.0.0.5')
		for query, expected in [('Core', 'NP-04'), ('NP-05', 'NP-05'), ('10.0.0.4', 'NP-04'), ('Mumbai', 'NP-05')]:
			with self.subTest(query=query):
				response = self.client.get(reverse('devices:device_list'), {'q': query})
				self.assertContains(response, expected)
				self.assertEqual(len(response.context['devices']), 1)

	def test_type_and_status_filters_can_be_combined(self):
		self.add_device('NP-06', 'Router one', Device.DeviceType.ROUTER, Device.Status.OFFLINE, 'Chennai', '10.0.0.6')
		self.add_device('NP-07', 'Router two', Device.DeviceType.ROUTER, Device.Status.ONLINE, 'Chennai', '10.0.0.7')
		self.add_device('NP-08', 'Server one', Device.DeviceType.SERVER, Device.Status.OFFLINE, 'Chennai', '10.0.0.8')
		response = self.client.get(reverse('devices:device_list'), {
			'device_type': Device.DeviceType.ROUTER,
			'status': Device.Status.OFFLINE,
		})
		self.assertEqual(list(response.context['devices'].values_list('device_id', flat=True)), ['NP-06'])


class SeedDevicesCommandTests(TestCase):
	def run_seed(self):
		output = StringIO()
		call_command('seed_devices', stdout=output)
		return output.getvalue()

	def test_seed_creates_expected_inventory_and_is_idempotent(self):
		first_output = self.run_seed()
		self.assertEqual(Device.objects.count(), 15)
		self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
		self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
		self.assertEqual(Device.objects.values('location').distinct().count(), 5)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(), 5)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.SWITCH).count(), 5)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.SERVER).count(), 5)
		self.assertIn('Created: 15', first_output)
		second_output = self.run_seed()
		self.assertEqual(Device.objects.count(), 15)
		self.assertIn('Created: 0', second_output)
		self.assertIn('Existing: 15', second_output)

	def test_seed_preserves_existing_learner_record(self):
		original = Device.objects.create(
			device_id='NP-CHN-RTR-01',
			device_name='Learner-owned device',
			device_type=Device.DeviceType.ROUTER,
			ip_address='192.168.10.1',
			status=Device.Status.OFFLINE,
			location='Chennai',
		)
		self.run_seed()
		original.refresh_from_db()
		self.assertEqual(original.device_name, 'Learner-owned device')
		self.assertEqual(Device.objects.count(), 15)
