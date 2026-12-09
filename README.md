# Super Market Billing System

A desktop-based Super Market Billing System developed using **Python**, **Tkinter**, and **MySQL**. This project helps manage products, customers, suppliers, billing, and inventory through an easy-to-use graphical interface.

---

## Features

- 🔐 Login System
- 📊 Dashboard
- 📦 Product Management
  - Add Product
  - Update Product
  - Delete Product
  - Search Product
  - Product Image Upload
- 👥 Customer Management
  - Add Customer
  - Update Customer
  - Delete Customer
  - Search Customer
- 🚚 Supplier Management *(Under Development)*
- 🧾 Billing Module
  - Product search and cart
  - GST and discount calculations
  - Checkout and stock deduction
  - Cash, Card, and UPI payments
- 📈 Sales Reports
  - Date-range and payment filters
  - Invoice history and invoice details
  - Sales, GST, and discount summaries
  - Top-products report
  - CSV export
- ⚙ Settings and Roles
  - Shop profile and low-stock limit
  - Admin and cashier accounts
  - Password updates and user management

---

## Technologies Used

- Python 3
- Tkinter
- MySQL
- Pillow (Image Processing)
- tkcalendar
- Git & GitHub

---

## 📂 Project Structure

```
SuperMarket/
│
├── backup/
├── database/
├── images/
├── modules/
│   ├── product.py
│   ├── customer.py
│   ├── supplier.py
├── reports/
├── dashboard.py
├── login.py
├── .gitignore
└── README.md
```

---

##  Installation

1. Clone the repository

```bash
git clone https://github.com/mano77896/SuperMarket.git
```

2. Install required packages

```bash
pip install -r requirements.txt
```

3. Run the automated setup script:

```powershell
.\setup.ps1
```

The script prompts for the MySQL password, imports `schema.sql`, creates `.env`, and asks for the initial administrator username and password.
Passwords are stored as salted hashes; legacy plaintext passwords are migrated after a successful login.

4. Run the application:

```powershell
python login.py
```

## Testing

Run the automated test suite with:

```powershell
python -m unittest discover -s tests -v
```

Database tests require MySQL, the configured `.env` file, and the project schema.

---

##  Project Status

✅ Login Module Completed

✅ Dashboard Completed

✅ Product Module Completed

✅ Customer Module Completed

✅ Supplier Module completed 

✅ Billing Module Completed

✅ Sales Reports Completed

✅ Settings and Role Management Completed

---

##  Developer

MANO S,
Junior Python & Web Developer

---

##  Future Improvements

- Barcode Scanner Support
- PDF Bill Generation
- Sales Analytics Dashboard
- User Roles (Admin/Cashier)
- Stock Alerts
