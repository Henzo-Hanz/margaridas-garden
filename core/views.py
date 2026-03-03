from django.shortcuts import render

# Create your views here.

def index(request):
    context = {
        'user_name': 'Henzo',
        'flower_colors': ['pink', 'purple', 'rose', 'yellow', 'lavender', 'peach']
    }
    return render(request, 'index.html', context)

def login(request):
    return render(request, 'login.html')
