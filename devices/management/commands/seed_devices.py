from django.core.management.base import BaseCommand

from devices.models import Device


DEVICES = [
    ('NP-CHN-RTR-01', 'Chennai Core Router', 'Router', '10.10.1.1', 'Online', 'Chennai'),
    ('NP-BLR-RTR-02', 'Bengaluru Edge Router', 'Router', '10.20.1.1', 'Online', 'Bengaluru'),
    ('NP-HYD-RTR-03', 'Hyderabad Branch Router', 'Router', '10.30.1.1', 'Offline', 'Hyderabad'),
    ('NP-CBE-RTR-04', 'Coimbatore WAN Router', 'Router', '10.40.1.1', 'Online', 'Coimbatore'),
    ('NP-MUM-RTR-05', 'Mumbai Core Router', 'Router', '10.50.1.1', 'Online', 'Mumbai'),
    ('NP-CHN-SW-06', 'Chennai Distribution Switch', 'Switch', '10.10.2.10', 'Online', 'Chennai'),
    ('NP-BLR-SW-07', 'Bengaluru Access Switch', 'Switch', '10.20.2.10', 'Offline', 'Bengaluru'),
    ('NP-HYD-SW-08', 'Hyderabad Core Switch', 'Switch', '10.30.2.10', 'Online', 'Hyderabad'),
    ('NP-CBE-SW-09', 'Coimbatore Floor Switch', 'Switch', '10.40.2.10', 'Online', 'Coimbatore'),
    ('NP-MUM-SW-10', 'Mumbai Access Switch', 'Switch', '10.50.2.10', 'Online', 'Mumbai'),
    ('NP-CHN-SRV-11', 'Chennai Monitoring Server', 'Server', '10.10.3.20', 'Online', 'Chennai'),
    ('NP-BLR-SRV-12', 'Bengaluru Log Server', 'Server', '10.20.3.20', 'Online', 'Bengaluru'),
    ('NP-HYD-SRV-13', 'Hyderabad Application Server', 'Server', '10.30.3.20', 'Offline', 'Hyderabad'),
    ('NP-CBE-SRV-14', 'Coimbatore Backup Server', 'Server', '10.40.3.20', 'Online', 'Coimbatore'),
    ('NP-MUM-SRV-15', 'Mumbai Database Server', 'Server', '10.50.3.20', 'Offline', 'Mumbai'),
]


class Command(BaseCommand):
    help = 'Create the 15 NetPulse practice devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0
        for device_id, name, device_type, ip_address, status, location in DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name,
                    'device_type': device_type,
                    'ip_address': ip_address,
                    'status': status,
                    'location': location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(self.style.SUCCESS(f'Created: {created_count}'))
        self.stdout.write(f'Existing: {existing_count}')
        self.stdout.write(f'Current total devices: {Device.objects.count()}')