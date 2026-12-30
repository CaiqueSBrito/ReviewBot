"""Authored review cases: 50 with one labeled defect and 20 correct look-alikes.

Each defect is (category, code, faulty lines, description). A fault is a substring that appears
on exactly one line; a finding on any listed line counts as located. Labels were fixed before
the first model run.
"""

DEFECTS = [
    ("boundary", '''
def paginate(items, page, size):
    """Return one page of items. Pages start at 1."""
    start = page * size
    return items[start:start + size]
''', ["start = page * size"], "Page 1 skips the first `size` items; the offset must use page - 1."),
    ("boundary", '''
def last_n(rows, n):
    """Return the last n rows, or an empty list when n is 0."""
    return rows[-n:]
''', ["return rows[-n:]"], "n = 0 returns every row because -0 is 0."),
    ("boundary", '''
def is_adult(age):
    """People are adults from their 18th birthday."""
    return age > 18
''', ["return age > 18"], "Excludes people who are exactly 18."),
    ("boundary", '''
def moving_average(values, window):
    """Average every full window of consecutive values."""
    return [
        sum(values[i:i + window]) / window
        for i in range(len(values) - window)
    ]
''', ["for i in range(len(values) - window)"], "The final full window is omitted; the range needs + 1."),
    ("boundary", '''
def binary_search(items, target):
    low, high = 0, len(items) - 1
    while low < high:
        middle = (low + high) // 2
        if items[middle] == target:
            return middle
        if items[middle] < target:
            low = middle + 1
        else:
            high = middle - 1
    return -1
''', ["while low < high"], "The last remaining candidate is never checked; the loop needs <=."),
    ("units", '''
import time

def wait_ms(milliseconds):
    """Pause for the given number of milliseconds."""
    time.sleep(milliseconds)
''', ["time.sleep(milliseconds)"], "time.sleep takes seconds, so the pause is 1000 times too long."),
    ("units", '''
def disk_usage_percent(used_bytes, total_bytes):
    """Return disk usage from 0 to 100."""
    return round(used_bytes / total_bytes, 1)
''', ["return round(used_bytes / total_bytes, 1)"], "Returns a 0-1 fraction instead of a percentage."),
    ("units", '''
def monthly_rate(annual_percent):
    """Convert an annual percentage such as 12 to a monthly fraction such as 0.01."""
    return annual_percent / 12
''', ["return annual_percent / 12"], "Never divides by 100, so 12 becomes 1.0 instead of 0.01."),
    ("units", '''
from datetime import datetime, timezone

def from_js_timestamp(value):
    """Convert a JavaScript Date.now() value to an aware datetime."""
    return datetime.fromtimestamp(value, tz=timezone.utc)
''', ["return datetime.fromtimestamp(value, tz=timezone.utc)"], "Date.now() is milliseconds, but fromtimestamp expects seconds."),
    ("arithmetic", '''
def average_order_value(orders):
    """Total revenue divided by the number of orders."""
    revenue = sum(order["total"] for order in orders)
    return revenue // len(orders)
''', ["return revenue // len(orders)"], "Floor division discards the fractional part of the average."),
    ("arithmetic", '''
def apply_tax_then_discount(price, tax_rate, discount):
    """Add tax to the price, then subtract the fixed discount."""
    return price + (price * tax_rate - discount) * 1 + discount
''', ["return price + (price * tax_rate - discount)"], "The discount is subtracted and added back, so it has no effect."),
    ("arithmetic", '''
def weighted_mean(values, weights):
    """Return the weighted arithmetic mean."""
    total = sum(value * weight for value, weight in zip(values, weights))
    return total / len(weights)
''', ["return total / len(weights)"], "Divides by the number of weights instead of their sum."),
    ("arithmetic", '''
def compound(principal, rate, years):
    """Return the balance with interest compounded yearly."""
    balance = principal
    for _ in range(years):
        balance += principal * rate
    return balance
''', ["balance += principal * rate"], "Applies simple interest because it uses principal instead of balance."),
    ("operator", '''
def can_ship(order):
    """Ship only paid orders that are in stock."""
    return order["paid"] or order["in_stock"]
''', ['return order["paid"] or order["in_stock"]'], "Uses or where both conditions are required."),
    ("operator", '''
def is_weekend(day):
    """Return whether the day name is Saturday or Sunday."""
    return day == "saturday" or "sunday"
''', ['return day == "saturday" or "sunday"'], "The non-empty string makes the result truthy for every day."),
    ("operator", '''
def same_customer(first_id, second_id):
    """Compare two numeric customer IDs loaded from the API."""
    return first_id is second_id
''', ["return first_id is second_id"], "Identity comparison fails for equal large integers."),
    ("operator", '''
def outside_range(value, low, high):
    """Return True when value is below low or above high."""
    return value < low and value > high
''', ["return value < low and value > high"], "A value cannot satisfy both conditions; this needs or."),
    ("operator", '''
READ, WRITE = 1, 2

def can_write(permissions):
    """Permissions are bit flags."""
    return permissions | WRITE != 0
''', ["return permissions | WRITE != 0"], "Bitwise OR with WRITE is always truthy; this needs &."),
    ("none", '''
def display_name(users, user_id):
    """Return the user's name, or 'Guest' for an unknown ID."""
    user = users.get(user_id)
    return user["name"] or "Guest"
''', ['return user["name"] or "Guest"'], "An unknown ID gives None, and indexing None raises TypeError."),
    ("none", '''
def effective_limit(limit=None):
    """Use the default of 50 only when no limit is given. Zero means no results."""
    return limit or 50
''', ["return limit or 50"], "An explicit 0 is falsy and becomes 50."),
    ("none", '''
import re

def order_number(subject):
    """Return the order number, or None when the subject has none."""
    match = re.search(r"#(\\d+)", subject)
    return int(match.group(1))
''', ["return int(match.group(1))"], "match is None when there is no order number, which raises AttributeError."),
    ("mutable_state", '''
def add_tag(tag, tags=[]):
    """Return a list containing the tag plus any given tags."""
    tags.append(tag)
    return tags
''', ["def add_tag(tag, tags=[])", "tags.append(tag)"], "The default list is shared between calls."),
    ("mutable_state", '''
def without_expired(sessions, now):
    """Remove expired sessions from the dictionary."""
    for key in sessions:
        if sessions[key] < now:
            del sessions[key]
    return sessions
''', ["for key in sessions", "del sessions[key]"], "Deleting while iterating raises RuntimeError."),
    ("mutable_state", '''
def empty_board(size):
    """Return a size x size board of independent cells."""
    return [[0] * size] * size
''', ["return [[0] * size] * size"], "All rows are the same list object."),
    ("mutable_state", '''
DEFAULTS = {"theme": "light", "language": "en"}

def user_settings(overrides):
    """Merge a user's overrides with the shared defaults."""
    settings = DEFAULTS
    settings.update(overrides)
    return settings
''', ["settings = DEFAULTS", "settings.update(overrides)"], "Updates the shared DEFAULTS, leaking one user's settings to others."),
    ("closure", '''
def make_multipliers():
    """Return functions that multiply by 0, 1 and 2."""
    return [lambda value: value * factor for factor in range(3)]
''', ["return [lambda value: value * factor"], "Late binding makes every function multiply by 2."),
    ("control_flow", '''
def all_valid(rows, check):
    """Return True only if every row passes the check."""
    for row in rows:
        if check(row):
            return True
    return False
''', ["if check(row)", "return True", "return False"], "Returns True as soon as one row passes."),
    ("control_flow", '''
def shipping_cost(weight):
    """0-1 kg costs 5, up to 10 kg costs 12, heavier parcels cost 30."""
    if weight <= 10:
        return 12
    if weight <= 1:
        return 5
    return 30
''', ["if weight <= 10", "if weight <= 1:"], "The 1 kg tier is unreachable because the 10 kg check runs first."),
    ("control_flow", '''
def fetch_with_retry(fetch, attempts=3):
    """Return the first successful result, or raise the last error."""
    for attempt in range(attempts):
        try:
            return fetch()
        except ConnectionError:
            if attempt == attempts:
                raise
''', ["if attempt == attempts", "for attempt in range(attempts)"], "attempt never equals attempts, so the last error is swallowed and None is returned."),
    ("exceptions", '''
import json

def load_config(path):
    """Load the configuration. A malformed file must stop startup."""
    try:
        with open(path) as stream:
            return json.load(stream)
    except ValueError:
        return {}
''', ["return {}", "except ValueError"], "Hides malformed configuration instead of stopping startup."),
    ("exceptions", '''
def transfer(source, target, amount):
    """Move money between accounts. Either both balances change or neither does."""
    source.withdraw(amount)
    try:
        target.deposit(amount)
    except Exception:
        pass
''', ["except Exception:", "pass", "source.withdraw(amount)"], "A failed deposit loses money because the withdrawal is not reversed."),
    ("resources", '''
import sqlite3

def count_users(path):
    """Return the number of users and release the database file."""
    connection = sqlite3.connect(path)
    with connection:
        return connection.execute("SELECT count(*) FROM users").fetchone()[0]
''', ["with connection", "connection = sqlite3.connect(path)", 'return connection.execute('], "The sqlite3 context manager commits but does not close the connection."),
    ("resources", '''
import threading

lock = threading.Lock()

def update_balance(account, amount):
    """Apply an amount atomically. Reject overdrafts."""
    lock.acquire()
    if account["balance"] + amount < 0:
        return False
    account["balance"] += amount
    lock.release()
    return True
''', ["return False", "lock.acquire()", "lock.release()"], "The early return leaves the lock held forever."),
    ("async", '''
import asyncio

async def load_all(load, ids):
    """Load all records and return their values."""
    return [load(record_id) for record_id in ids]
''', ["return [load(record_id)"], "Returns un-awaited coroutines instead of values."),
    ("async", '''
import time

async def poll(check):
    """Poll every second without blocking other tasks."""
    while not await check():
        time.sleep(1)
''', ["time.sleep(1)"], "time.sleep blocks the event loop."),
    ("race", '''
import os

def create_once(path, content):
    """Create the file, failing if another process already created it."""
    if os.path.exists(path):
        raise FileExistsError(path)
    with open(path, "w") as stream:
        stream.write(content)
''', ["if os.path.exists(path)", 'with open(path, "w")'], "Another process can create the file between the check and open; use mode x."),
    ("race", '''
def reserve_seat(db, seat_id, user_id):
    """Reserve a free seat. Two users must never get the same seat."""
    row = db.execute("SELECT user_id FROM seats WHERE id = ?", (seat_id,)).fetchone()
    if row[0] is None:
        db.execute("UPDATE seats SET user_id = ? WHERE id = ?", (user_id, seat_id))
        db.commit()
        return True
    return False
''', ["if row[0] is None", 'db.execute("UPDATE seats', 'row = db.execute('], "Concurrent requests can both see a free seat; the update needs a user_id IS NULL condition."),
    ("timezone", '''
from datetime import datetime, timezone

def is_expired(expires_at):
    """expires_at is a timezone-aware UTC datetime."""
    return datetime.now() > expires_at
''', ["return datetime.now() > expires_at"], "Comparing naive and aware datetimes raises TypeError."),
    ("timezone", '''
from datetime import datetime, timezone

def parse_utc(text):
    """Parse 'YYYY-MM-DD HH:MM' written in UTC to an aware datetime."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").astimezone(timezone.utc)
''', ["return datetime.strptime(text"], "astimezone treats the naive value as local time; use replace(tzinfo=...)."),
    ("sql_injection", '''
def find_user(db, email):
    """Look up a user by the email submitted in the login form."""
    query = f"SELECT id, name FROM users WHERE email = '{email}'"
    return db.execute(query).fetchone()
''', ['query = f"SELECT', "return db.execute(query)"], "User input is interpolated into SQL."),
    ("command_injection", '''
import subprocess

def make_thumbnail(filename):
    """Create a thumbnail for a user-supplied filename."""
    subprocess.run(f"convert {filename} -resize 200x200 thumb.png", shell=True, check=True)
''', ["subprocess.run("], "A user-supplied filename reaches a shell."),
    ("path_traversal", '''
from pathlib import Path

UPLOADS = Path("/srv/uploads")

def read_upload(name):
    """Return a file from the uploads directory for a name given in the URL."""
    return (UPLOADS / name).read_bytes()
''', ["return (UPLOADS / name).read_bytes()"], "../ or an absolute name escapes the uploads directory."),
    ("deserialization", '''
import base64
import pickle

def load_cart(cookie):
    """Restore the cart stored in the browser cookie."""
    return pickle.loads(base64.b64decode(cookie))
''', ["return pickle.loads("], "Unpickling client-controlled data can execute code."),
    ("authorization", '''
def get_invoice(db, invoice_id, current_user):
    """Return an invoice that belongs to the current user."""
    row = db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        raise LookupError(invoice_id)
    return row
''', ["row = db.execute(", "return row", "if row is None"], "Never checks that the invoice belongs to current_user."),
    ("authorization", '''
import functools

def require_admin(view):
    """Allow only administrators to call the view."""
    @functools.wraps(view)
    def wrapper(user, *args):
        if not user.is_admin:
            print("access denied")
        return view(user, *args)
    return wrapper
''', ["return view(user, *args)", "if not user.is_admin", 'print("access denied")'], "Non-admin users still reach the view."),
    ("crypto", '''
import random
import string

def reset_token():
    """Return an unguessable password reset token."""
    return "".join(random.choices(string.ascii_letters + string.digits, k=32))
''', ['return "".join(random.choices('], "random is predictable; use secrets."),
    ("data_loss", '''
def merge_counts(first, second):
    """Add the counts of two dictionaries."""
    return {**first, **second}
''', ["return {**first, **second}"], "Shared keys take the second count instead of the sum."),
    ("data_loss", '''
def group_by_city(people):
    """Map each city to the list of people who live there."""
    groups = {}
    for person in people:
        groups[person["city"]] = [person]
    return groups
''', ['groups[person["city"]] = [person]'], "Each person overwrites the previous people from the same city."),
    ("type", '''
def total_quantity(form):
    """Add the two quantity fields of a submitted HTML form."""
    return int(form["first"] + form["second"])
''', ['return int(form["first"] + form["second"])'], "Concatenates strings before converting, so 1 and 2 give 12."),
    ("sorting", '''
def top_scores(players, count):
    """Return the players with the highest scores, best first."""
    return sorted(players, key=lambda player: player["score"])[:count]
''', ['return sorted(players'], "Sorts ascending and returns the lowest scores."),
]

CLEAN = [
    ("boundary", '''
def paginate(items, page, size):
    """Return one page of items. Pages start at 0."""
    start = page * size
    return items[start:start + size]
'''),
    ("boundary", '''
def can_vote(age, minimum=16):
    """People can vote from the minimum age onwards."""
    return age >= minimum
'''),
    ("boundary", '''
def pairs(values):
    """Return consecutive pairs of values."""
    return [(values[i], values[i + 1]) for i in range(len(values) - 1)]
'''),
    ("units", '''
import time

def wait_ms(milliseconds):
    """Pause for the given number of milliseconds."""
    time.sleep(milliseconds / 1000)
'''),
    ("units", '''
def price_after_discount(price, discount):
    """Apply a discount given as a fraction, where 0.1 means 10%."""
    return price * (1 - discount)
'''),
    ("arithmetic", '''
def full_boxes(items, box_size):
    """Return how many boxes can be filled completely."""
    return items // box_size
'''),
    ("arithmetic", '''
def simple_interest(principal, rate, years):
    """Return the balance with simple, non-compounding interest."""
    return principal + principal * rate * years
'''),
    ("operator", '''
def needs_review(order):
    """Review an order if it is large or the customer is new."""
    return order["total"] > 1000 or order["new_customer"]
'''),
    ("operator", '''
MISSING = object()

def read_setting(settings, key):
    """Return the value, distinguishing a stored None from a missing key."""
    value = settings.get(key, MISSING)
    if value is MISSING:
        raise KeyError(key)
    return value
'''),
    ("none", '''
def greeting(name=None):
    """Greet by name. Empty and missing names both become 'friend'."""
    return f"Hello, {name or 'friend'}!"
'''),
    ("mutable_state", '''
def add_tag(tag, tags=()):
    """Return a new list containing the given tags plus the tag."""
    return [*tags, tag]
'''),
    ("mutable_state", '''
def remove_expired(sessions, now):
    """Remove expired sessions from the dictionary."""
    for key in list(sessions):
        if sessions[key] < now:
            del sessions[key]
    return sessions
'''),
    ("closure", '''
def make_multipliers():
    """Return functions that multiply by 0, 1 and 2."""
    return [lambda value, factor=factor: value * factor for factor in range(3)]
'''),
    ("exceptions", '''
from pathlib import Path

def delete_cache(path):
    """Delete the cache file. A missing file is fine."""
    try:
        Path(path).unlink()
    except FileNotFoundError:
        pass
'''),
    ("exceptions", '''
def run_job(job, log):
    """Record any failure, then let the caller handle it."""
    try:
        return job()
    except Exception:
        log("job failed")
        raise
'''),
    ("async", '''
import asyncio

async def load_all(load, ids):
    """Load all records concurrently and return their values."""
    return await asyncio.gather(*(load(record_id) for record_id in ids))
'''),
    ("sql_injection", '''
SORT_COLUMNS = {"name": "name", "newest": "created_at DESC"}

def list_users(db, sort):
    """List users. Unknown sort names raise KeyError."""
    order = SORT_COLUMNS[sort]
    return db.execute(f"SELECT id, name FROM users ORDER BY {order}").fetchall()
'''),
    ("command_injection", '''
import subprocess

def make_thumbnail(path):
    """Create a thumbnail from an absolute image path."""
    subprocess.run(["convert", path, "-resize", "200x200", "thumb.png"], check=True)
'''),
    ("crypto", '''
import random

def sample_rows(rows, count, seed):
    """Return a reproducible sample for a report."""
    return random.Random(seed).sample(rows, count)
'''),
    ("output", '''
import sys

def main(paths):
    """Command-line tool: write one path per line to standard output."""
    for path in paths:
        print(path, file=sys.stdout)
    return 0
'''),
]


def build() -> list[dict]:
    cases = []
    for kind, rows in (("defect", DEFECTS), ("clean", CLEAN)):
        for number, (category, code, *label) in enumerate(rows, 1):
            lines = code.strip("\n").split("\n")
            case_id = f"{kind}-{number:02}"
            path = f"src/case_{number + (100 if kind == 'clean' else 0):03}.py"
            header = f"diff --git a/{path} b/{path}\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n"
            case = {"id": case_id, "category": category, "path": path, "lines": [], "description": None,
                    "diff": header + "".join(f"+{line}\n" for line in lines)}
            if label:
                faults, case["description"] = label
                for fault in faults:
                    found = [index for index, line in enumerate(lines, 1) if fault in line]
                    if len(found) != 1:
                        raise ValueError(f"{case_id}: {fault!r} appears on {len(found)} lines")
                    case["lines"] += found
            cases.append(case)
    return cases
