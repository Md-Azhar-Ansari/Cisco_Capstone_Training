from django.db.models import Count, Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
	totals = Device.objects.aggregate(
		total=Count('pk'),
		locations=Count('location', distinct=True),
	)
	totals['online'] = Device.objects.filter(status=Device.Status.ONLINE).count()
	totals['offline'] = Device.objects.filter(status=Device.Status.OFFLINE).count()
	return render(request, 'devices/dashboard.html', {'totals': totals})


def device_list(request):
	devices = Device.objects.all()
	search = request.GET.get('q', '').strip()
	device_type = request.GET.get('device_type', '')
	status = request.GET.get('status', '')

	if search:
		devices = devices.filter(
			Q(device_name__icontains=search)
			| Q(device_id__icontains=search)
			| Q(ip_address__icontains=search)
			| Q(location__icontains=search)
		)
	if device_type in Device.DeviceType.values:
		devices = devices.filter(device_type=device_type)
	if status in Device.Status.values:
		devices = devices.filter(status=status)

	return render(request, 'devices/device_list.html', {
		'devices': devices,
		'search': search,
		'selected_type': device_type,
		'selected_status': status,
		'device_types': Device.DeviceType.choices,
		'statuses': Device.Status.choices,
	})
