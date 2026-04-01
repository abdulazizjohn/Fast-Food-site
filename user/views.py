from django.contrib.auth import login, logout, update_session_auth_hash
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required

from .forms import RegisterForm, AuthenticationForm, ProfileUpdateForm
from shop.models import Order


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(data=request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            # Registration through site should create a regular user.
            user.is_staff = False
            user.is_superuser = False
            user.save()
            return redirect('login')
    else:
        form = RegisterForm()

    context = {
        'form': form
    }
    return render(request, 'user/register.html', context)


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('index')

    form = AuthenticationForm()
    context = {
        'form': form
    }
    return render(request, 'user/login.html', context)


@login_required(login_url='login')
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required(login_url='login')
def profile(request):
    context = {}
    if request.method == 'POST':
        if 'old_password' in request.POST:
            old_password = request.POST.get('old_password')
            new_password = request.POST.get('new_password')
            if request.user.check_password(old_password):
                if len(new_password) >= 4:
                    request.user.set_password(new_password)
                    request.user.save()
                    update_session_auth_hash(request, request.user)
                    context['password_success'] = "Parol muvaffaqiyatli yangilandi."
                else:
                    context['password_error'] = "Yangi parol 4 belgidan kam bo'lmasligi kerak."
            else:
                context['password_error'] = "Joriy parol noto'g'ri."
            context['active_tab'] = 'settings'
        else:
            user = request.user
            form = ProfileUpdateForm(data=request.POST, instance=user, files=request.FILES)
            if form.is_valid():
                form.save()
            else:
                context['form'] = form
            context['active_tab'] = 'info'

    orders = (
        Order.objects
        .filter(user=request.user)
        .order_by('-created')
        .prefetch_related('orderproduct_set__product')
    )

    order_summaries = []
    for o in orders:
        items = []
        total = 0
        for op in o.orderproduct_set.all():
            if not op.product:
                continue
            items.append({
                'name': op.product.name,
                'qty': op.quantity,
            })
            total += float(op.price) * int(op.quantity)

        order_summaries.append({
            'order': o,
            'items': items,
            'total': total,
        })

    context['orders'] = order_summaries
    return render(request, 'user/profile.html', context=context)