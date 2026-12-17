# MediCare – Online Medical Store and Pharmacy Management System

A Flask + SQLite starter project using separate HTML, CSS and JavaScript files.

## Features
- Customer registration and login
- Medicine catalogue, search and category filter
- Shopping cart and checkout
- Cash on Delivery and clearly labelled demo online payment
- Prescription upload and pharmacist approval workflow
- Customer order history and delivery status tracking
- Admin dashboard, medicine/stock management, prescription review and order management

## Requirements
- Python 3.10+
- pip

## Run locally
1. Extract the project ZIP.
2. Open a terminal in the `medicare_pharmacy` folder.
3. Create and activate a virtual environment (recommended):
   - Windows: `python -m venv venv` then `venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv venv` then `source venv/bin/activate`
4. Install packages: `pip install -r requirements.txt`
5. Start: `python app.py`
6. Open: http://127.0.0.1:5000

The SQLite database (`medicare.db`) and `uploads/` folder are created automatically.

## Demo administrator
- Email: `admin@medicare.com`
- Password: `Admin@123`

Change this password and the Flask secret key before deployment. The demo admin account is created only when the database is first initialized.

## Important demo limitations
- “Demo Online Payment” is a simulated payment status. It does not charge a card or use a real payment gateway.
- Prescription approval is a basic demonstration workflow. A qualified pharmacist must review prescriptions and local pharmacy laws must be followed.
- This is an educational project, not production-ready healthcare software. Before real deployment, add CSRF protection, rate limiting, secure production secrets, HTTPS, audit logs, stronger validation, privacy controls, tested backups, and a real payment provider integration.
- Use a production WSGI server (not Flask's development server) for deployment.
>>>>>>> 70bffde (Fix folders)
