# CampusPass

CampusPass lets students find college events, reserve numbered seats and manage tickets. Organizers publish programs, upload posters and set prices in rupees. The app runs on a Windows laptop with Python 3.12 and SQLite.

![Student selecting a numbered seat for the robotics showcase](docs/screenshots/seat-selection.webp)

## Screenshots

These screenshots follow a booking made in a temporary demo database. The default installation starts with Campus Code Night and Sunset Cultural Fest.

| Screen | What to try |
|---|---|
| [Sign in](docs/screenshots/sign-in.webp) | Choose attendee login, admin login or student registration. |
| [Admin program editor](docs/screenshots/admin-editor.webp) | Edit the college, venue, guest, date, price, capacity and event photos. |
| [Desktop booking](docs/screenshots/seat-selection.webp) | Pick a college, review the ticket price and select an available seat. |
| [Confirmed ticket](docs/screenshots/ticket.webp) | View the seat number, booking reference, price and cancellation action. |
| [Mobile layout](docs/screenshots/mobile.webp) | Browse the same event and manage the reservation at phone width. |

## Architecture

Flask serves Jinja templates, static CSS and vanilla JavaScript. The browser calls same-origin JSON endpoints using a signed login session. Each request opens its own SQLite connection. When two users request the same seat, a partial unique index lets one reservation commit. The other browser receives HTTP 409 and refreshes availability.

| Data | How the app uses it |
|---|---|
| Accounts | Password hashes, roles and the address for confirmation emails |
| Events and event images | Program details, venue, capacity, current price and up to four resized photos |
| Seats | Numbered inventory for each event |
| Bookings | Owner, seat, attendee, price at booking time, token digest and cancellation time |
| Settings | Persistent session signing key |

**Integrations:** Open-Meteo supplies outdoor forecasts. Optional encrypted SMTP sends booking receipts after a successful commit. Both integrations can fail independently of the reservation.

**Testing:** The pytest suite exercises account permissions, data migration, private booking access, cancellation, rebooking, capacity changes, image validation, mail outcomes, weather caching and simultaneous requests. It uses temporary file-backed databases and mocked external services.

## Run on your Windows desktop

1. Install Python 3.12 for Windows with the Python launcher from [python.org](https://www.python.org/downloads/windows/). If already installed, check with `py -3.12 --version`.
2. In GitHub select **Code → Download ZIP**, extract it, then open the folder containing **app.py** and **requirements.txt**. Alternatively, use Git:

```powershell
git clone https://github.com/saibalu44/CampusPass.git
cd CampusPass
```

3. Click the File Explorer address bar, type **powershell**, and press Enter. This starts PowerShell in the right folder, including on OneDrive-managed desktops.
4. Run the following lines one at a time. Installation needs internet. Tests work offline after installation.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m flask --app app:create_app create-admin organizer
.\.venv\Scripts\python.exe -m flask --app app:create_app run
```

5. Leave PowerShell open. Visit **http://127.0.0.1:5000/** or open **http://127.0.0.1:5000/api/events** to see the JSON. Press Ctrl+C in PowerShell to stop. Next time, run only the final command from the same folder.
6. If port 5000 is busy, use the command below and visit **http://127.0.0.1:5001/**.

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app run --port 5001
```

If PowerShell cannot find requirements.txt, use `dir` and open the folder where app.py appears. If it cannot find py, install Python with the launcher, then reopen PowerShell. The default database is instance/events.sqlite3. Keep it when updating the app. Tests use their own temporary databases.

## Admin and user walkthrough

During the one-time create-admin command, choose and confirm a password of 10–128 characters. Characters are hidden while you type. Choose a unique username. There is no default admin password.

1. Open the home page, select **Admin login**, and sign in as **organizer** with your chosen password.
2. Choose **New program**. Enter the program name and description, college, venue, venue address or directions, city, date, indoor/outdoor setting, chief guest name and designation or bio, and **Price per seat (₹)**. Use 0 for a free program. Set **Total seats** (1–500, default 5). Under **Event photos**, choose up to four JPEG, PNG or WebP images, each at most 2 MiB and 16 megapixels. The first image becomes the cover. Preview your choices, then publish.
3. To edit a program, select it in the admin dropdown and click **Save changes**. Existing photos stay unless you choose replacement files or select **Remove gallery** and save. Capacity can increase or decrease. To shrink it, all active seat numbers must fit within the new total. Cancelled bookings keep their history. Users can browse the photos with the arrow buttons and see how many seats are available.
4. Click **Sign out**. Select **Create user account**, choose a username, a receipt email and a password, then sign in using **User login**. Select its college, choose the program from the sidebar, review the guest and venue details, choose a seat and book it. Use a private window for a second account while the first stays signed in.
5. Program management requires an admin login on the server. Ticket creation, lookup and cancellation require a user login. New bookings belong to that account, and lookup/cancellation also require their private booking token.

**Updating from the first version:** Stop Flask and back up your existing instance folder. Extract the updated source into the project folder containing app.py, retaining instance/events.sqlite3 (or your COLLEGE_DB file). Startup adds account and program fields in place. Sign in on the original browser tab to associate older tickets whose private tokens are still in that tab. Closing that tab can lose those tokens.

## Prices, booking limits and confirmation emails

Each signed-in user can hold **two active tickets per program** across tabs and devices. Changing the attendee name does not reset the count. Cancellation frees one place in the allowance. Old bookings remain valid. The booking stores the price at the time of reservation. Updating a program changes future prices only. Prices are displayed in INR and this app does not process payments.

The college selector lists colleges from published programs. Its sidebar shows every program for the selected college. New users supply their email at registration. Existing users see **Save your email for ticket confirmations** on the booking page. Enter it once. API clients with a legacy account can POST a JSON object with an email field to /api/account/email using their login session before booking.

**Enable outgoing mail on your Windows desktop.** Use an existing SMTP mailbox that supports encrypted SMTP. The following example uses Gmail. If eligible, enable 2-Step Verification and create a Google App Password for Campus Pass. Use that app password when prompted. Run these commands in the same PowerShell window that starts Flask. If Flask is already running, stop it with Ctrl+C first.

```powershell
$env:CAMPUS_MAIL_HOST = 'smtp.gmail.com'
$env:CAMPUS_MAIL_PORT = '465'
$env:CAMPUS_MAIL_USER = Read-Host 'Your sender email address'
$secret = Read-Host 'Your sender mailbox app password' -AsSecureString
$env:CAMPUS_MAIL_PASSWORD = [System.Net.NetworkCredential]::new('', $secret).Password
Remove-Variable secret
.\.venv\Scripts\python.exe -m flask --app app:create_app run
```

These settings last for that PowerShell session. The recipient is the signed-in account's saved address. A successful reservation triggers one email attempt after the database transaction commits. The receipt includes account username, attendee name, seat number, event, college, venue, date, ticket price and reference. It excludes the private management token. The server reports **accepted** when the SMTP provider accepts the message. Check the recipient inbox and spam folder. On missing configuration or a mail error, the page reports the delivery problem and keeps the reservation valid. There is no automated mail retry. [Google App Password help](https://support.google.com/mail/answer/185833)

**PythonAnywhere:** The Windows environment settings do not transfer to the host. Configure the same four CAMPUS_MAIL_* variables privately in the WSGI environment before creating the app, then reload. Free hosting may restrict outbound SMTP, so verify delivery with a test booking on the host. Local desktop delivery uses your own internet connection.

## How a booking works

The page fetches /api/events, then the selected event's seats. A radio button chooses a seat. The browser submits JSON to Flask. Flask validates the event, seat and trimmed name, generates a reference and private token, then inserts a booking in a short SQLite transaction. A partial unique index protects each active event/seat pair even when requests arrive together. The successful response updates the seat map and booking panel. A stale tab receives HTTP 409 and refreshes the seats while keeping the typed name.

Only token digests are stored in the database. The browser keeps the reference and raw token in sessionStorage. Refreshing the tab restores authorized lookups. Closing the tab can lose management access, while the seat remains reserved. Cancellation timestamps the specific reservation, allowing the seat to be booked again.

| File or directory | Purpose |
|---|---|
| app.py | Flask factory, startup, request-scoped connections, routes and booking authorization |
| accounts.py | Registration, login, logout, receipt email and admin creation |
| programs.py and event_images.py | Admin program writes, capacity changes and validated event galleries |
| confirmation.py | SMTP receipt composition and delivery outcomes |
| schema.sql | Events, seats, bookings, composite foreign key and partial unique index |
| weather.py | Open-Meteo requests, response validation and 30-minute per-process cache |
| templates/index.html | Event selector, seat form and bookings panel |
| static/ | Browser fetch logic, responsive styling and accessible states |
| tests/ | Offline API, persistence, weather and concurrency checks |

## Account and program API

Send JSON for writes. POST /api/register accepts username, password and email and creates a user (201). POST /api/login accepts username, password and role (user or admin) and returns a session cookie (200). Keep the cookie for subsequent requests. POST /api/logout accepts an empty JSON object. POST /api/admin/programs publishes a program (201); PUT /api/admin/programs/<id> updates the program (200). Both accept title, description, college, venue, address, city, chief_guest, guest_details, date (YYYY-MM-DD) and setting (Indoor/Outdoor). Use price_paise to set the integer INR amount in paise (12550 means ₹125.50). Coordinates are optional for older API clients. Optional fields: total_seats (integer 1–500) and images (an array of up to four base64-encoded image files, without data URL prefixes). Omitting images preserves the gallery on edit, and an empty array clears it. Event listings include image_count and total_seats. GET /api/events/<id>/images/<index> returns a JPEG, starting at index 0. Pillow validates and resizes images before they are saved alongside the program in SQLite. Only trusted console operators can create admins. Missing sessions return 401 on protected routes and a wrong role returns 403.

## REST API

Examples below use event 1. Event IDs are returned by the events endpoint. Dates are ISO calendar dates. Example references and dates illustrate the format.

| Request | Successful response |
|---|---|
| GET /api/events | 200, `{"events":[{"id":1,"title":"Campus Code Night","description":"An evening of live coding and student demos.","venue":"Campus Auditorium","city":"Visakhapatnam","date":"2026-12-11","setting":"Indoor","latitude":17.729,"longitude":83.317}, ...]}` |
| GET /api/events/1/seats | 200, `{"event_id":1,"seats":[{"seat_number":1,"available":true}, ...]}` |
| POST /api/bookings | 201, `{"price_paise":0,"email_status":"accepted","reference":"<reference>","management_token":"<token>","event_id":1,"seat_number":1,"attendee_name":"Demo Student","status":"active"}` |
| GET /api/bookings/<reference> | 200, reference, event_id, seat_number, attendee_name, price_paise and status |
| DELETE /api/bookings/<reference> | 200, same booking fields as lookup with status cancelled, including repeat cancellation |
| GET /api/events/2/forecast | 200, `{"status":"available","date":"2026-12-12","rain_probability":35}` or `{"status":"unavailable","date":"2026-12-12"}`. Indoor events return status indoor with their date. |

Errors use `{"error":"code","message":"human-readable explanation"}`. Booking conflicts return 409 with code seat_taken. Invalid fields, unowned seats, and malformed JSON return 400. An unsupported content type returns 415. Unknown events return 404. Missing bearer credentials return 401. Unknown references and mismatched tokens both return 404. Ticket allowance and a stale expected_price_paise also return 409 (ticket_limit or price_changed). email_status may be accepted, failed or unconfigured. Names allow 1–80 characters after trimming. Event and seat numbers must be positive JSON integers. Public seat responses reveal only numbers and availability.

### Try the API in another PowerShell window

Start Flask first. This walkthrough chooses a currently open seat. Keep the same PowerShell window for all the steps. If the event is full, cancel one of your bookings or choose the other event.

```powershell
$api = 'http://127.0.0.1:5000/api'
$user = Read-Host 'Existing attendee username'
$secret = Read-Host 'Password' -AsSecureString
$loginBody = @{username=$user; password=([System.Net.NetworkCredential]::new('', $secret)).Password; role='user'} | ConvertTo-Json
Invoke-RestMethod "$api/login" -Method Post -SessionVariable loginSession -ContentType 'application/json' -Body $loginBody
Remove-Variable loginBody,secret
$events = (Invoke-RestMethod "$api/events").events
$events | Format-Table id,title,date
$id = $events[0].id
$seats = (Invoke-RestMethod "$api/events/$id/seats").seats
$seats | Format-Table
$seat = ($seats | Where-Object available | Select-Object -First 1).seat_number
$body = @{event_id=$id; seat_number=$seat; attendee_name='Demo Student'} | ConvertTo-Json
$b = Invoke-RestMethod -WebSession $loginSession "$api/bookings" -Method Post -ContentType 'application/json' -Body $body
$headers = @{Authorization="Bearer $($b.management_token)"}
$url = "$api/bookings/$($b.reference)"
Invoke-RestMethod -WebSession $loginSession $url -Headers $headers
try {
    Invoke-RestMethod -WebSession $loginSession "$api/bookings" -Method Post -ContentType 'application/json' -Body $body
} catch {
    [int]$_.Exception.Response.StatusCode  # Expected 409
}
Invoke-RestMethod -WebSession $loginSession $url -Method Delete -Headers $headers
```

## Weather

The outdoor date is two calendar days after first setup in Asia/Kolkata. The server requests the daily maximum precipitation probability for that date. Existing venues keep their stored coordinates. For a new venue, the server looks up the entered Indian city through Open-Meteo geocoding. An unavailable city match or a blocked request uses the fallback. Successful responses are cached for 30 minutes. The indoor event skips the API. Dates outside today through day 15, missing data and network errors display “Forecast unavailable”. A separate frontend request loads weather while seats remain usable. Dates stay fixed after setup, including after they pass. The app is a non-commercial portfolio demo and displays attribution with live forecasts. [Open-Meteo documentation](https://open-meteo.com/en/docs) · [API terms](https://open-meteo.com/en/terms)

## Deploy on PythonAnywhere Beginner

Replace **YOUR_USERNAME** below with your PythonAnywhere username. These steps use the free subdomain assigned to your account. No payment gateway or weather API key is needed.

1. Create a free account. The Bash commands below clone this public repository. For manual upload, use **Files** to upload the extracted source into /home/YOUR_USERNAME/campus-pass so that app.py is directly inside that directory, then skip the git clone line.
2. From **Consoles**, open **Bash**. Run the following commands for a new deployment. Choose a Python version offered on your Web tab. The example uses Python 3.12. The virtual environment and web app must use the same version.

```bash
cd /home/YOUR_USERNAME
mkdir -p college-event-data
git clone https://github.com/saibalu44/CampusPass.git campus-pass
cd campus-pass
python3.12 -m venv /home/YOUR_USERNAME/campus-venv
/home/YOUR_USERNAME/campus-venv/bin/python -m pip install -r requirements.txt
/home/YOUR_USERNAME/campus-venv/bin/python -m pytest -q
```

3. Open **Web → Add a new web app**. Accept the assigned domain, choose **Manual configuration**, then the same Python version. In **Virtualenv**, enter `/home/YOUR_USERNAME/campus-venv`. Set **Source code** to `/home/YOUR_USERNAME/campus-pass`.
4. Open the **WSGI configuration file** linked on the Web tab. Replace its sample application with the following, substituting your username in both paths. Save. Flask serves its own static files by default.

```python
import os
import sys

sys.path.insert(0, "/home/YOUR_USERNAME/campus-pass")
os.environ["COLLEGE_DB"] = "/home/YOUR_USERNAME/college-event-data/events.sqlite3"
from app import create_app

application = create_app()
```

Before the first reload, create the hosted admin in the same database as WSGI. Run in the PythonAnywhere Bash console:

```bash
cd /home/YOUR_USERNAME/campus-pass
export COLLEGE_DB=/home/YOUR_USERNAME/college-event-data/events.sqlite3
/home/YOUR_USERNAME/campus-venv/bin/python -m flask --app app:create_app create-admin organizer
```

5. Return to **Web** and click **Reload**. Open the assigned HTTPS address, then append `/api/events` to check JSON. The WSGI service starts Flask. The cloud database is outside the application and static directories, so updating source files and reloading preserves bookings.
6. For errors, open the **Error log** link under **Web → Log files** and read the newest traceback. For an import error, check the virtualenv version and the directory containing app.py. For “unable to open database file,” check that college-event-data exists in your home, matches the WSGI path exactly, and is writable by your account.
7. Free web apps expire after one month. Before the expiry shown on the Web tab, sign in and use its **extend/run-until** control to renew. Free accounts limit outbound connections. A blocked weather call should display the fallback while bookings continue.

[Official Flask deployment guide](https://help.pythonanywhere.com/pages/Flask/) · [Free account features](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/) · [Outbound access](https://help.pythonanywhere.com/pages/403ForbiddenError)

## Two-minute interview demo

| Time | Action |
|---|---|
| 0:00–0:20 | Sign in as a user, then open the home URL in two independent tabs. Choose Campus Code Night in both and select available seat 1 in each. |
| 0:20–0:45 | In tab A, enter a name and book. Show the booking reference. Refresh A and point out that it restores the booking. |
| 0:45–1:05 | In tab B, enter another name and submit without refreshing. Read the conflict message and show that the seat is booked and the name remains. |
| 1:05–1:30 | In tab A, cancel the original booking. In B, click Refresh seats, select seat 1, and book it successfully. |
| 1:30–2:00 | Choose Sunset Cultural Fest. Show its dated rain probability and attribution or the fallback. Explain that weather has a separate request and never controls the booking transaction. |

Cancel the final demo booking to leave seat 1 available for your next interview.
