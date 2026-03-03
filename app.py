from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'clothesrent_secret_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///rentals.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── Models ───────────────────────────────────────────────────────────────────

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    listings = db.relationship('Listing', backref='owner', lazy=True)
    cart_items = db.relationship('CartItem', backref='user', lazy=True)
    orders = db.relationship('Order', backref='user', lazy=True)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    listings = db.relationship('Listing', backref='category', lazy=True)

class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    size = db.Column(db.String(20), nullable=True)
    price_per_day = db.Column(db.Float, nullable=False)
    available = db.Column(db.Boolean, default=True)
    image_url = db.Column(db.String(500), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    cart_items = db.relationship('CartItem', backref='listing', lazy=True)
    order_items = db.relationship('OrderItem', backref='listing', lazy=True)

class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey('listing.id'), nullable=False)
    from_date = db.Column(db.Date, nullable=False)
    to_date = db.Column(db.Date, nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def days(self):
        return max((self.to_date - self.from_date).days, 1)

    @property
    def subtotal(self):
        return self.days * self.listing.price_per_day

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default='Confirmed')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey('listing.id'), nullable=False)
    from_date = db.Column(db.Date, nullable=False)
    to_date = db.Column(db.Date, nullable=False)
    price_per_day = db.Column(db.Float, nullable=False)
    days = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Float, nullable=False)

# ─── Helpers ──────────────────────────────────────────────────────────────────

def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None

def cart_count():
    user = current_user()
    return len(user.cart_items) if user else 0

app.jinja_env.globals['current_user'] = current_user
app.jinja_env.globals['cart_count'] = cart_count

# ─── Auth ─────────────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register'))
        user = User(name=name, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        session['user_id'] = user.id
        flash(f'Welcome, {user.name}!', 'success')
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(request.args.get('next') or url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Logged out.', 'info')
    return redirect(url_for('index'))

# ─── Home ─────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    featured = Listing.query.filter_by(available=True).order_by(Listing.created_at.desc()).limit(8).all()
    categories = Category.query.all()
    return render_template('index.html', featured=featured, categories=categories)

# ─── Listings ─────────────────────────────────────────────────────────────────

@app.route('/listings')
def listings():
    q = request.args.get('q', '').strip()
    cat_id = request.args.get('category', type=int)
    size_f = request.args.get('size', '').strip()
    avail_f = request.args.get('available', '')

    query = Listing.query
    if q:
        query = query.filter(Listing.title.ilike(f'%{q}%') | Listing.description.ilike(f'%{q}%'))
    if cat_id:
        query = query.filter_by(category_id=cat_id)
    if size_f:
        query = query.filter_by(size=size_f)
    if avail_f == '1':
        query = query.filter_by(available=True)

    items = query.order_by(Listing.created_at.desc()).all()
    categories = Category.query.all()
    return render_template('listings.html', listings=items, categories=categories,
                           q=q, cat_id=cat_id, size_f=size_f, avail_f=avail_f)

@app.route('/listings/new', methods=['GET', 'POST'])
def new_listing():
    user = current_user()
    if not user:
        flash('Please log in to list an item.', 'warning')
        return redirect(url_for('login', next=url_for('new_listing')))
    categories = Category.query.all()
    if request.method == 'POST':
        item = Listing(
            title=request.form['title'].strip(),
            description=request.form.get('description', '').strip(),
            size=request.form.get('size', '').strip(),
            price_per_day=float(request.form.get('price') or 0),
            image_url=request.form.get('image_url', '').strip() or None,
            category_id=request.form.get('category_id', type=int),
            owner_id=user.id
        )
        db.session.add(item)
        db.session.commit()
        flash('Listing created!', 'success')
        return redirect(url_for('view_listing', item_id=item.id))
    return render_template('new_listing.html', categories=categories)

@app.route('/listings/<int:item_id>')
def view_listing(item_id):
    item = Listing.query.get_or_404(item_id)
    today = date.today().isoformat()
    return render_template('view_listing.html', item=item, today=today)

@app.route('/listings/<int:item_id>/edit', methods=['GET', 'POST'])
def edit_listing(item_id):
    item = Listing.query.get_or_404(item_id)
    user = current_user()
    if not user or item.owner_id != user.id:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('view_listing', item_id=item_id))
    categories = Category.query.all()
    if request.method == 'POST':
        item.title = request.form['title'].strip()
        item.description = request.form.get('description', '').strip()
        item.size = request.form.get('size', '').strip()
        item.price_per_day = float(request.form.get('price') or 0)
        item.image_url = request.form.get('image_url', '').strip() or None
        item.category_id = request.form.get('category_id', type=int)
        db.session.commit()
        flash('Listing updated!', 'success')
        return redirect(url_for('view_listing', item_id=item.id))
    return render_template('edit_listing.html', item=item, categories=categories)

@app.route('/listings/<int:item_id>/delete', methods=['POST'])
def delete_listing(item_id):
    item = Listing.query.get_or_404(item_id)
    user = current_user()
    if not user or item.owner_id != user.id:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('view_listing', item_id=item_id))
    CartItem.query.filter_by(listing_id=item_id).delete()
    db.session.delete(item)
    db.session.commit()
    flash('Listing deleted.', 'info')
    return redirect(url_for('my_listings'))

@app.route('/my-listings')
def my_listings():
    user = current_user()
    if not user:
        return redirect(url_for('login'))
    items = Listing.query.filter_by(owner_id=user.id).order_by(Listing.created_at.desc()).all()
    return render_template('my_listings.html', listings=items)

# ─── Cart ─────────────────────────────────────────────────────────────────────

@app.route('/cart')
def cart():
    user = current_user()
    if not user:
        flash('Please log in to view your cart.', 'warning')
        return redirect(url_for('login'))
    items = CartItem.query.filter_by(user_id=user.id).all()
    total = sum(i.subtotal for i in items)
    return render_template('cart.html', items=items, total=total)

@app.route('/cart/add/<int:item_id>', methods=['POST'])
def cart_add(item_id):
    user = current_user()
    if not user:
        flash('Please log in to add items to cart.', 'warning')
        return redirect(url_for('login', next=url_for('view_listing', item_id=item_id)))
    listing = Listing.query.get_or_404(item_id)
    if not listing.available:
        flash('This item is currently rented out.', 'warning')
        return redirect(url_for('view_listing', item_id=item_id))
    # Check not already in cart
    existing = CartItem.query.filter_by(user_id=user.id, listing_id=item_id).first()
    if existing:
        flash('Already in your cart.', 'info')
        return redirect(url_for('cart'))
    from_date = datetime.strptime(request.form['from_date'], '%Y-%m-%d').date()
    to_date = datetime.strptime(request.form['to_date'], '%Y-%m-%d').date()
    if to_date <= from_date:
        flash('Return date must be after pickup date.', 'danger')
        return redirect(url_for('view_listing', item_id=item_id))
    cart_item = CartItem(user_id=user.id, listing_id=item_id, from_date=from_date, to_date=to_date)
    db.session.add(cart_item)
    db.session.commit()
    flash(f'"{listing.title}" added to cart!', 'success')
    return redirect(url_for('cart'))

@app.route('/cart/remove/<int:cart_item_id>', methods=['POST'])
def cart_remove(cart_item_id):
    user = current_user()
    item = CartItem.query.get_or_404(cart_item_id)
    if user and item.user_id == user.id:
        db.session.delete(item)
        db.session.commit()
        flash('Item removed from cart.', 'info')
    return redirect(url_for('cart'))

@app.route('/cart/checkout', methods=['POST'])
def checkout():
    user = current_user()
    if not user:
        return redirect(url_for('login'))
    items = CartItem.query.filter_by(user_id=user.id).all()
    if not items:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('cart'))
    total = sum(i.subtotal for i in items)
    order = Order(user_id=user.id, total=total, status='Confirmed')
    db.session.add(order)
    db.session.flush()
    for ci in items:
        oi = OrderItem(
            order_id=order.id,
            listing_id=ci.listing_id,
            from_date=ci.from_date,
            to_date=ci.to_date,
            price_per_day=ci.listing.price_per_day,
            days=ci.days,
            total=ci.subtotal
        )
        ci.listing.available = False
        db.session.add(oi)
        db.session.delete(ci)
    db.session.commit()
    flash(f'Order #{order.id} placed successfully!', 'success')
    return redirect(url_for('order_detail', order_id=order.id))

# ─── Orders ───────────────────────────────────────────────────────────────────

@app.route('/orders')
def orders():
    user = current_user()
    if not user:
        return redirect(url_for('login'))
    user_orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=user_orders)

@app.route('/orders/<int:order_id>')
def order_detail(order_id):
    user = current_user()
    order = Order.query.get_or_404(order_id)
    if not user or order.user_id != user.id:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('orders'))
    return render_template('order_detail.html', order=order)

@app.route('/orders/<int:order_id>/cancel', methods=['POST'])
def cancel_order(order_id):
    user = current_user()
    order = Order.query.get_or_404(order_id)
    if not user or order.user_id != user.id:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('orders'))
    if order.status == 'Confirmed':
        order.status = 'Cancelled'
        for oi in order.items:
            oi.listing.available = True
        db.session.commit()
        flash(f'Order #{order.id} cancelled.', 'info')
    else:
        flash('Cannot cancel this order.', 'warning')
    return redirect(url_for('order_detail', order_id=order.id))

@app.route('/orders/<int:order_id>/return', methods=['POST'])
def return_order(order_id):
    user = current_user()
    order = Order.query.get_or_404(order_id)
    if not user or order.user_id != user.id:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('orders'))
    if order.status in ('Confirmed', 'Rented'):
        order.status = 'Returned'
        for oi in order.items:
            oi.listing.available = True
        db.session.commit()
        flash(f'Order #{order.id} marked as returned. Items are available again.', 'success')
    return redirect(url_for('order_detail', order_id=order.id))

# ─── Seed ─────────────────────────────────────────────────────────────────────

@app.route('/seed')
def seed():
    if User.query.count() > 0:
        flash('Database already seeded.', 'info')
        return redirect(url_for('index'))

    # Categories
    cats = ['Dresses', 'Suits', 'Casual', 'Party', 'Traditional', 'Formal']
    cat_objs = {}
    for c in cats:
        obj = Category(name=c)
        db.session.add(obj)
        db.session.flush()
        cat_objs[c] = obj

    # Demo user
    demo = User(name='Demo User', email='demo@demo.com',
                password_hash=generate_password_hash('demo1234'))
    db.session.add(demo)
    db.session.flush()

    # Sample listings
    items = [
        ('Floral Summer Dress', 'A beautiful floral dress perfect for summer events.', 'M', 12.0, 'Dresses',
         'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400'),
        ('Classic Black Evening Gown', 'Elegant floor-length gown for formal occasions.', 'S', 25.0, 'Formal',
         'https://images.unsplash.com/photo-1535295972055-1c762f4483e5?w=400'),
        ('Slim Fit Business Suit', 'Sharp charcoal suit for interviews and corporate events.', 'L', 30.0, 'Suits',
         'https://images.unsplash.com/photo-1593030761757-71fae45fa0e7?w=400'),
        ('Sequin Party Dress', 'Glittery sequin dress that shines at every party.', 'M', 20.0, 'Party',
         'https://images.unsplash.com/photo-1566206091558-7f218b696731?w=400'),
        ('Bridal Lehenga Set', 'Traditional bridal lehenga with embroidery.', 'M', 80.0, 'Traditional',
         'https://images.unsplash.com/photo-1610189020012-8b60b9b1b7e5?w=400'),
        ('Navy Blue Casual Shirt', 'Comfortable cotton casual shirt for everyday wear.', 'XL', 8.0, 'Casual',
         'https://images.unsplash.com/photo-1596755389378-c31d21fd1273?w=400'),
        ('Tuxedo with Bow Tie', 'Classic black tuxedo set including bow tie.', 'L', 40.0, 'Formal',
         'https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=400'),
        ('Boho Maxi Dress', 'Free-spirited bohemian maxi dress for festivals.', 'S', 15.0, 'Casual',
         'https://images.unsplash.com/photo-1485968579580-b6d095142e6e?w=400'),
        ('Red Cocktail Dress', 'Stunning red knee-length cocktail dress.', 'XS', 18.0, 'Party',
         'https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=400'),
        ('Sherwaani Groom Set', 'Royal embroidered sherwani for the groom.', 'M', 90.0, 'Traditional',
         'https://images.unsplash.com/photo-1610189020011-8b60b9b1b7e5?w=400'),
        ('White Linen Blazer', 'Light and breezy linen blazer for summer events.', 'L', 22.0, 'Suits',
         'https://images.unsplash.com/photo-1481966115753-963394378f23?w=400'),
        ('Flared Denim Jumpsuit', 'Trendy denim jumpsuit with flared legs.', 'M', 10.0, 'Casual',
         'https://images.unsplash.com/photo-1541643600914-78b084683702?w=400'),
    ]

    for title, desc, size, price, cat, img in items:
        listing = Listing(
            title=title, description=desc, size=size,
            price_per_day=price, category_id=cat_objs[cat].id,
            owner_id=demo.id, image_url=img
        )
        db.session.add(listing)

    db.session.commit()
    flash('Sample data seeded! Login with demo@demo.com / demo1234', 'success')
    return redirect(url_for('index'))

# ─── Init & Run ───────────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)

