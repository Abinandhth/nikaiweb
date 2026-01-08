from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Restroom, Sensor
import uuid

def index(request):
    if request.user.is_authenticated:
        if not request.user.restrooms.exists():
            return redirect('activation')
    return render(request, 'landing/index.html')

@login_required
def activation(request):
    # Removed check to allow adding multiple restrooms
     # Validating multiple restrooms allowed
    # if request.user.restrooms.exists():
    #     return redirect('index')
        
    if request.method == 'POST':
        try:
            name = request.POST.get('restroom_name')
            latitude = request.POST.get('latitude')
            longitude = request.POST.get('longitude')
            capacity = request.POST.get('capacity')
            status = request.POST.get('status')
            
            # Create Restroom
            restroom = Restroom.objects.create(
                restroom_id=f"R-{str(uuid.uuid4())[:8]}", 
                name=name,
                latitude=float(latitude),
                longitude=float(longitude),
                capacity=int(capacity),
                status=status,
                admin=request.user
            )

            # Link Sensors
            sensor_map = {
                'sensor_ammonia': 'Ammonia',
                'sensor_smoke': 'Smoke',
                'sensor_footfall': 'Footfall'
            }
            
            for field, type_name in sensor_map.items():
                sid = request.POST.get(field)
                if sid:
                    # Try to link existing or create new
                    sensor, created = Sensor.objects.get_or_create(
                        sensor_id=sid,
                        defaults={
                            'sensor_type': type_name, 
                            'restroom': restroom
                        }
                    )
                    if not created:
                        sensor.restroom = restroom
                        sensor.save()


            return redirect('dashboard')
        except Exception as e:
            # helpful for debugging if something goes wrong
             print(f"Error in activation: {e}")
             return render(request, 'landing/activation.html', {'error': 'Error activating facility. Please check inputs.'})

    return render(request, 'landing/activation.html')

from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Avg, Count
from django.db.models.functions import TruncDay, TruncHour

@login_required
def dashboard(request, restroom_id=None):
    try:
        if restroom_id:
            restroom = request.user.restrooms.get(restroom_id=restroom_id)
        else:
            restroom = request.user.restrooms.first()
            
        if not restroom:
            return redirect('activation')
    except Restroom.DoesNotExist:
         # If specific ID not found, fallback to first or list
         return redirect('restroom_list')
    except Exception:
        return redirect('activation')

    # Date Filter
    date_str = request.GET.get('date')
    if date_str:
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    else:
        selected_date = timezone.now().date()

    # Sensors
    ammonia_sensor = restroom.sensors.filter(sensor_type='Ammonia').first()
    footfall_sensor = restroom.sensors.filter(sensor_type='Footfall').first()
    
    # 1. Ammonia Data (Today/Selected Date)
    ammonia_labels = []
    ammonia_data = []
    current_ammonia = 0
    ammonia_status = 'Normal'

    if ammonia_sensor:
        readings = ammonia_sensor.readings.filter(timestamp__date=selected_date).order_by('timestamp')
        ammonia_labels = [r.timestamp.strftime('%H:%M') for r in readings]
        ammonia_data = [r.value for r in readings]
        if readings.exists():
            current_ammonia = round(sum(ammonia_data) / len(ammonia_data), 1)
            if current_ammonia > 25:
                ammonia_status = 'Critical'

    # 2. Footfall Data (Daily - Hourly)
    footfall_daily_labels = []
    footfall_daily_data = []
    total_footfall_today = 0

    if footfall_sensor:
        # Mock aggregation: grouping by hour. Since mock data is sparse, we might need to be careful.
        # Ideally using TruncHour, but for simple mock data, let's just show readings if they are 'per event' or sum them if 'per interval'.
        # Our mock `populate_mock_data` created random values. Let's assume they are "counts reported every X minutes".
        daily_readings = footfall_sensor.readings.filter(timestamp__date=selected_date)
        total_footfall_today = int(sum([r.value for r in daily_readings]))
        
        # Aggregate by hour
        hourly_data = daily_readings.annotate(hour=TruncHour('timestamp')).values('hour').annotate(count=Count('id')).order_by('hour')
        # Actually effectively needed sum of 'value' if value is count.
        # Let's simple plot the raw values for now as mock data is "count per interval"
        footfall_daily_labels = [r.timestamp.strftime('%H:%M') for r in daily_readings]
        footfall_daily_data = [int(r.value) for r in daily_readings]

    # 3. Footfall Data (Monthly)
    footfall_monthly_labels = []
    footfall_monthly_data = []
    
    if footfall_sensor:
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=30)
        monthly_readings = footfall_sensor.readings.filter(timestamp__date__range=[start_date, end_date])
        
        # Aggregate by day
        # Note: SQLite handling of dates can be tricky with Django aggregation sometimes, but works mostly.
        # If this fails with strict database backends, we might need specific DB functions.
        # For simple prototype, let's iterate.
        daily_counts = {}
        for r in monthly_readings:
            day_str = r.timestamp.strftime('%d %b')
            daily_counts[day_str] = daily_counts.get(day_str, 0) + int(r.value)
        
        footfall_monthly_labels = list(daily_counts.keys())
        footfall_monthly_data = list(daily_counts.values())

    return render(request, 'landing/dashboard.html', {
        'restroom': restroom,
        'selected_date': selected_date.strftime('%Y-%m-%d'),
        'current_ammonia': current_ammonia,
        'ammonia_status': ammonia_status,
        'ammonia_labels': ammonia_labels,
        'ammonia_data': ammonia_data,
        'total_footfall_today': total_footfall_today,
        'footfall_daily_labels': footfall_daily_labels,
        'footfall_daily_data': footfall_daily_data,
        'footfall_monthly_labels': footfall_monthly_labels,
        'footfall_monthly_data': footfall_monthly_data,
        'page': 'overview',
    })

@login_required
def restroom_list(request):
    restrooms = request.user.restrooms.all()
    if not restrooms.exists():
        return redirect('activation')
        
    return render(request, 'landing/restroom_list.html', {
        'restrooms': restrooms,
        'page': 'restrooms'
    })

@login_required
def settings_view(request):
    return render(request, 'landing/settings.html', {'page': 'settings'})

def admin_register(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            return render(request, 'landing/admin_register.html', {'error': 'Passwords do not match'})

        if User.objects.filter(username=username).exists():
            return render(request, 'landing/admin_register.html', {'error': 'Username already exists'})

        if User.objects.filter(email=email).exists():
            return render(request, 'landing/admin_register.html', {'error': 'Email already exists'})

        try:
            user = User.objects.create_user(username=username, email=email, password=password)
            user.is_staff = True
            user.save()
            # Redirect to login
            return redirect('login') 
        except Exception as e:
             return render(request, 'landing/admin_register.html', {'error': f'Error creating account: {e}'})

    return render(request, 'landing/admin_register.html')

from django.contrib.auth import authenticate, login
from django.contrib.auth.forms import AuthenticationForm

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('dashboard')
    else:
        form = AuthenticationForm()
    
    return render(request, 'landing/login.html', {'form': form})
