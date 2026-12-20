import calendar
from datetime import date
from typing import List, Optional, Tuple


SeedTxTuple = Tuple[str, float, str, str, date, bool, Optional[str]]

DEFAULT_BUDGETS: List[Tuple[str, float]] = [
    ("Food", 15000.0),
    ("Rent", 18000.0),
    ("Shopping", 8000.0),
    ("Transportation", 5000.0),
    ("Entertainment", 4000.0),
    ("Bills", 6000.0),
    ("Healthcare", 3000.0),
    ("Education", 5000.0),
    ("Travel", 12000.0),
    ("Flights & Rail", 10000.0),
    ("Hotels & Stays", 8000.0),
    ("Weekend Trips", 6000.0),
    ("Investments", 15000.0),
]


def shift_month_day(ref: date, months_back: int, target_day: int) -> date:
    """Return a valid date `months_back` months before `ref`, clamping current-month days to `ref.day`."""
    total_months = ref.year * 12 + (ref.month - 1) - months_back
    year, month_idx = divmod(total_months, 12)
    month = month_idx + 1
    max_day = calendar.monthrange(year, month)[1]
    if months_back == 0:
        max_day = min(max_day, ref.day)
    return date(year, month, max(1, min(target_day, max_day)))


def build_realistic_transactions(reference_date: Optional[date] = None) -> List[SeedTxTuple]:
    """Generate a balanced 3-month real-world personal finance ledger in INR."""
    ref = reference_date or date.today()
    return [
        # Two months ago (M-2)
        ("Monthly Tech Company Salary Credit", 125000.0, "income", "Salary", shift_month_day(ref, 2, 1), False, None),
        ("2BHK Apartment Rent Transfer", 18000.0, "expense", "Rent", shift_month_day(ref, 2, 2), False, None),
        ("Amazon Ergonomic Wireless Mouse & Hub", 1899.0, "expense", "Shopping", shift_month_day(ref, 2, 5), False, None),
        ("Tata Power Electricity Utility Bill", 2240.0, "expense", "Bills", shift_month_day(ref, 2, 8), False, None),
        ("Myntra Festive Kurta & Sneakers", 3450.0, "expense", "Shopping", shift_month_day(ref, 2, 11), False, None),
        ("HDFC Nifty 50 Index Mutual Fund SIP", 15000.0, "expense", "Investments", shift_month_day(ref, 2, 14), False, None),
        ("Swiggy & Blinkit Weekly Groceries", 3820.0, "expense", "Food", shift_month_day(ref, 2, 18), False, None),
        ("IndiGo Flight Delhi to Bengaluru", 5600.0, "expense", "Travel", shift_month_day(ref, 2, 21), False, None),
        ("Airtel Fiber & Postpaid Plan", 1299.0, "expense", "Bills", shift_month_day(ref, 2, 24), False, None),
        ("Apollo Pharmacy & Dental Checkup", 1850.0, "expense", "Healthcare", shift_month_day(ref, 2, 27), False, None),
        # Last month (M-1)
        ("Monthly Tech Company Salary Credit", 125000.0, "income", "Salary", shift_month_day(ref, 1, 1), False, None),
        ("2BHK Apartment Rent Transfer", 18000.0, "expense", "Rent", shift_month_day(ref, 1, 2), False, None),
        ("Uber City Office Commute", 420.0, "expense", "Transportation", shift_month_day(ref, 1, 4), False, None),
        ("BigBasket Monthly Provisions", 4120.0, "expense", "Food", shift_month_day(ref, 1, 6), False, None),
        ("Flipkart Noise Cancelling Headphones", 4299.0, "expense", "Shopping", shift_month_day(ref, 1, 10), False, None),
        ("HDFC Nifty 50 Index Mutual Fund SIP", 15000.0, "expense", "Investments", shift_month_day(ref, 1, 14), False, None),
        ("IndianOil Petrol Pump Refill", 2400.0, "expense", "Transportation", shift_month_day(ref, 1, 17), False, None),
        ("Netflix 4K & Spotify Family Bundle", 828.0, "expense", "Entertainment", shift_month_day(ref, 1, 20), False, None),
        ("MakeMyTrip Weekend Hotel Stay", 4800.0, "expense", "Travel", shift_month_day(ref, 1, 24), False, None),
        ("Zomato Weekend Family Dinner", 1680.0, "expense", "Food", shift_month_day(ref, 1, 28), False, None),
        # Current month (M-0)
        ("Monthly Tech Company Salary", 125000.0, "income", "Salary", shift_month_day(ref, 0, 1), False, None),
        ("2BHK Apartment Rent Transfer", 18000.0, "expense", "Rent", shift_month_day(ref, 0, 2), False, None),
        ("Swiggy Gourmet Biryani Feast", 850.0, "expense", "Food", shift_month_day(ref, 0, 3), False, None),
        ("Uber City Office Commute", 320.0, "expense", "Transportation", shift_month_day(ref, 0, 4), False, None),
        ("Amazon Electronics Keyboard Upgrade", 4200.0, "expense", "Shopping", shift_month_day(ref, 0, 5), False, None),
        ("Reliance Jio Fiber Broadband", 999.0, "expense", "Bills", shift_month_day(ref, 0, 5), False, None),
        ("Zomato Weekend Dinner with Friends", 1450.0, "expense", "Food", shift_month_day(ref, 0, 6), False, None),
        ("Cult.fit Gym & Fitness Membership", 2200.0, "expense", "Healthcare", shift_month_day(ref, 0, 6), False, None),
        ("BookMyShow IMAX Movie Tickets", 900.0, "expense", "Entertainment", shift_month_day(ref, 0, 7), False, None),
        ("Nature's Basket Weekly Groceries", 3650.0, "expense", "Food", shift_month_day(ref, 0, 7), False, None),
        ("Freelance Technical Writing Stipend", 15000.0, "income", "Salary", shift_month_day(ref, 0, 8), False, None),
        ("Tata Power Electricity Utility Bill", 2450.0, "expense", "Bills", shift_month_day(ref, 0, 8), False, None),
        ("Blinkit Quick Groceries & Snacks", 480.0, "expense", "Food", shift_month_day(ref, 0, 9), False, None),
        (
            "Sony WH-1000XM5 Headphones (Croma Electronics)",
            24990.0,
            "expense",
            "Shopping",
            shift_month_day(ref, 0, 9),
            True,
            "High-ticket electronics outlier: ~6x above typical shopping spend",
        ),
        ("HDFC Nifty 50 Index Mutual Fund SIP", 15000.0, "expense", "Investments", shift_month_day(ref, 0, 10), False, None),
        ("IndiGo Flight Odisha to Pune", 4850.0, "expense", "Travel", shift_month_day(ref, 0, 12), False, None),
        ("Taj Vivanta Pune Weekend Stay", 4600.0, "expense", "Hotels & Stays", shift_month_day(ref, 0, 13), False, None),
        ("Savaari Intercity Cab & Lonavala Day Trip", 2350.0, "expense", "Weekend Trips", shift_month_day(ref, 0, 14), False, None),
        ("Zepto Fresh Fruits & Provisions", 740.0, "expense", "Food", shift_month_day(ref, 0, 15), False, None),
        ("IndianOil Petrol Pump Refill", 2150.0, "expense", "Transportation", shift_month_day(ref, 0, 17), False, None),
        ("MakeMyTrip IndiGo Return Flight Booking", 5420.0, "expense", "Flights & Rail", shift_month_day(ref, 0, 18), False, None),
        ("Apollo Pharmacy Multivitamins & Meds", 960.0, "expense", "Healthcare", shift_month_day(ref, 0, 19), False, None),
        ("Myntra Footwear & Casual Apparel", 2799.0, "expense", "Shopping", shift_month_day(ref, 0, 20), False, None),
    ]
