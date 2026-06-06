# WhatsApp Appointment Reminder System

A lightweight web app that lets staff book customer appointments, sends an instant WhatsApp confirmation, and automatically fires a reminder message when an appointment is within the next hour.

---

## Tech Stack

| Layer | Tool |
|---|---|
| Frontend / UI | Streamlit (Python) |
| Database | Supabase (PostgreSQL) |
| Messaging | Twilio WhatsApp API |
| Background jobs | APScheduler |
| Hosting | Run locally or deploy to Streamlit Cloud |

---

## How It Works (Data Flow)

1. **Staff fills out the form** — customer name, WhatsApp number, and appointment date/time.
2. **On submit**, the app saves the appointment to a Supabase `appointments` table (status: `confirmed`, `reminder_sent: false`).
3. **A confirmation WhatsApp message** is sent immediately via Twilio to the customer's number.
4. **A background scheduler** (APScheduler) runs every 5 minutes, querying Supabase for any confirmed appointments within the next 60 minutes that haven't been reminded yet.
5. **If a match is found**, a reminder WhatsApp is sent and `reminder_sent` is flipped to `true` so it only fires once.
6. **The dashboard** on the right side of the app fetches all appointments live from Supabase on each load/refresh, showing totals, upcoming count, and reminder status.

---

## Features

- ✅ Booking form (name, phone, date & time)
- ✅ Saves appointments to Supabase with status tracking
- ✅ Instant WhatsApp confirmation on booking
- ✅ Live appointments dashboard with metrics
- ✅ **Bonus:** Automatic 1-hour reminder via background scheduler
- ✅ Manual "Send Pending Reminders Now" trigger button

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/Suryansh-Sinha1/Whatsapp-automated-reminder.git
cd Whatsapp-automated-reminder
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure secrets

Create a `.streamlit/secrets.toml` file in the project root:

```toml
SUPABASE_URL       = "https://your-project.supabase.co"
SUPABASE_ANON_KEY  = "your-supabase-anon-key"

TWILIO_ACCOUNT_SID    = "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
TWILIO_AUTH_TOKEN     = "your-twilio-auth-token"
TWILIO_WHATSAPP_FROM  = "whatsapp:+14155238886"   # Twilio sandbox number
```

### 4. Set up the Supabase table

Run this SQL in your Supabase SQL editor:

```sql
create table appointments (
  id            uuid primary key default gen_random_uuid(),
  customer_name text not null,
  phone_number  text not null,
  appointment_time timestamptz not null,
  status        text default 'confirmed',
  reminder_sent boolean default false,
  created_at    timestamptz default now()
);
```

### 5. Run the app

```bash
streamlit run app.py
```

---

## Twilio WhatsApp Setup

This app uses Twilio's **WhatsApp Sandbox** (free). To receive messages, your customer's number must first opt in by sending `join <sandbox-keyword>` to the sandbox number. For production use, apply for a Twilio WhatsApp-approved number.

---

## The Hardest Part

The trickiest part was handling the background reminder scheduler inside a Streamlit app. Streamlit re-runs the entire script on every user interaction, which can spawn duplicate scheduler instances. The fix was to wrap the scheduler in `@st.cache_resource` — this ensures it only starts once per app process regardless of how many times Streamlit re-runs the script. Combined with `atexit.register(scheduler.shutdown)`, the scheduler is properly cleaned up when the server stops.

---

## Project Structure

```
.
├── app.py            # All application logic (UI, DB, messaging, scheduler)
├── requirements.txt  # Python dependencies
└── .gitignore
```

---

## Dependencies

```
streamlit
supabase
twilio
apscheduler
pandas
```
