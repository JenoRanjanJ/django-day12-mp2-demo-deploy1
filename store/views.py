from django.shortcuts import render, redirect, get_object_or_404
from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate
from .models import Product, Category, Order, OrderItem, ContactMessage
from .forms import OrderCreateForm, ContactForm, UserRegisterForm
from .cart import Cart

def register(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created for {username}! You can now log in.')
            return redirect('login')
    else:
        form = UserRegisterForm()
    return render(request, 'store/register.html', {'form': form})

def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            if 'next' in request.POST:
                return redirect(request.POST.get('next'))
            return redirect('product_list')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'store/login.html')

def product_list(request, category_slug=None):
    category = None
    categories = Category.objects.all()
    products = Product.objects.filter(available=True)
    
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)
    
    return render(request, 'store/product_list.html', {
        'category': category,
        'categories': categories,
        'products': products
    })

# Add the missing product_detail view
def product_detail(request, id, slug):
    product = get_object_or_404(Product, id=id, slug=slug, available=True)
    return render(request, 'store/product_detail.html', {'product': product})

def cart_detail(request):
    cart = Cart(request)
    return render(request, 'store/cart.html', {'cart': cart})

def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    quantity = int(request.POST.get('quantity', 1))
    
    cart.add(product=product, quantity=quantity)
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_items_count': len(cart),
            'message': f'{product.name} added to cart'
        })
    
    return redirect('cart_detail')

def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_items_count': len(cart),
            'message': f'{product.name} removed from cart'
        })
    
    return redirect('cart_detail')

def order_create(request):
    cart = Cart(request)
    
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            if request.user.is_authenticated:
                order.user = request.user
            order.save()
            
            for item in cart:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    price=item['price'],
                    quantity=item['quantity']
                )
            
            # Send order confirmation email
            subject = f'Order Confirmation - #{order.id}'
            message = render_to_string('store/order_confirmation_email.txt', {
                'order': order,
                'items': order.items.all(),
                'total_cost': order.get_total_cost()
            })
            
            send_mail(
                subject,
                message,
                settings.EMAIL_HOST_USER,
                [order.email],
                fail_silently=False,
            )
            
            # Send notification to admin
            admin_subject = f'New Order Received - #{order.id}'
            admin_message = f'New order received from {order.first_name} {order.last_name}. Total amount: ${order.get_total_cost()}'
            
            send_mail(
                admin_subject,
                admin_message,
                settings.EMAIL_HOST_USER,
                [settings.EMAIL_HOST_USER],  # Send to admin
                fail_silently=False,
            )
            
            # Clear the cart
            cart.clear()
            
            messages.success(request, f'Your order has been placed successfully! Order ID: #{order.id}')
            return render(request, 'store/order_confirmation.html', {'order': order})
    else:
        form = OrderCreateForm()
    
    return render(request, 'store/checkout.html', {'cart': cart, 'form': form})

def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_message = form.save()
            
            # Send email to admin
            subject = f'Customer Query: {contact_message.subject}'
            message = f'You have received a message from {contact_message.name} ({contact_message.email}):\n\n{contact_message.message}'
            
            send_mail(
                subject,
                message,
                settings.EMAIL_HOST_USER,
                [settings.EMAIL_HOST_USER],  # Send to admin
                fail_silently=False,
            )
            
            messages.success(request, 'Your message has been sent successfully! We will get back to you soon.')
            return redirect('contact')
    else:
        form = ContactForm()
    
    return render(request, 'store/contact.html', {'form': form})

@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created')
    return render(request, 'store/order_history.html', {'orders': orders})