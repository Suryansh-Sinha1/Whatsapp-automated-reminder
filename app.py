import streamlit as st
from supabase import create_client, Client
from twilio.rest import Client as TwilioClient
from datetime import datetime, timezone, timedelta
import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

# Configurations

st.set_page_config(
    page_title="Appointment Reminders",
    page_icon="💬",
    layout="wide",
)

@st.cache_resource
def get_supabase() -> Client:
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_ANON_KEY"],
    )

@st.cache_resource
def get_twilio() -> TwilioClient:
    return TwilioClient(
        st.secrets["TWILIO_ACCOUNT_SID"],
        st.secrets["TWILIO_AUTH_TOKEN"],
    )

supabase = get_supabase()
twilio   = get_twilio()

IST = timezone(timedelta(hours=5, minutes=30))  # Indian Standard Time

# Helper functions

def send_whatsapp(to_number: str, body: str) -> str:
    """
    Send a WhatsApp message via Twilio.
    Returns the message SID on success, or an error string.
    -------------------------------------------------------
    REAL SEND POINT: Replace this function's internals with
    any other messaging provider if needed.
    """
    try:
        msg = twilio.messages.create(
            body=body,
            from_=st.secrets["TWILIO_WHATSAPP_FROM"],   
            to=f"whatsapp:{to_number}",                  
        )
        return msg.sid
    except Exception as e:
        return f"ERROR: {e}"


def send_confirmation(name: str, phone: str, appt_time: datetime) -> str:
    formatted = appt_time.astimezone(IST).strftime("%A, %d %B %Y at %I:%M %p IST")
    body = (
        f"Hello {name}! 👋\n\n"
        f"Your appointment has been *confirmed*.\n\n"
        f"📅 *Date & Time:* {formatted}\n\n"
        f"See you soon! ✅"
    )
    return send_whatsapp(phone, body)


def send_reminder(name: str, phone: str, appt_time: datetime, minutes_until: int) -> str:
    formatted_time = appt_time.astimezone(IST).strftime("%I:%M %p IST")
    body = (
        f"⏰ *Reminder:* Hi {name}!\n\n"
        f"Your appointment is in *{minutes_until} minutes* "
        f"(at {formatted_time}).\n\n"
        f"Please make sure you're ready! See you soon. 🙌"
    )
    return send_whatsapp(phone, body)


# Database interactions

def save_appointment(name: str, phone: str, appt_time: datetime) -> dict:
    result = (
        supabase.table("appointments")
        .insert({
            "customer_name":    name,
            "phone_number":     phone,
            "appointment_time": appt_time.isoformat(),
            "status":           "confirmed",
            "reminder_sent":    False,
        })
        .execute()
    )
    return result.data[0] if result.data else {}


def fetch_appointments() -> pd.DataFrame:
    result = (
        supabase.table("appointments")
        .select("*")
        .order("appointment_time", desc=False)
        .execute()
    )
    if not result.data:
        return pd.DataFrame()
    df = pd.DataFrame(result.data)
    df["appointment_time"] = pd.to_datetime(df["appointment_time"], utc=True)
    df["created_at"]       = pd.to_datetime(df["created_at"],       utc=True)
    return df


def mark_reminder_sent(appt_id: str):
    supabase.table("appointments").update({"reminder_sent": True}).eq("id", appt_id).execute()


def check_and_send_reminders():
    """
    Background job: send reminders for appointments
    within the next 60 minutes that haven't been reminded.
    """
    now         = datetime.now(timezone.utc)
    one_hour    = now + timedelta(hours=1)

    result = (
        supabase.table("appointments")
        .select("*")
        .gte("appointment_time", now.isoformat())
        .lte("appointment_time", one_hour.isoformat())
        .eq("reminder_sent", False)
        .eq("status", "confirmed")
        .execute()
    )

    for appt in (result.data or []):
        appt_dt       = datetime.fromisoformat(appt["appointment_time"])
        if appt_dt.tzinfo is None:
            appt_dt = appt_dt.replace(tzinfo=timezone.utc)
        minutes_until = max(1, int((appt_dt - now).total_seconds() / 60))

        sid = send_reminder(
            appt["customer_name"],
            appt["phone_number"],
            appt_dt,
            minutes_until,
        )
        mark_reminder_sent(appt["id"])
        print(f"[Reminder] Sent to {appt['customer_name']} → SID: {sid}")


# Scheduler

@st.cache_resource
def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        check_and_send_reminders,
        trigger="interval",
        minutes=5,
        id="reminder_job",
        replace_existing=True,
    )
    scheduler.start()
    atexit.register(scheduler.shutdown)
    return scheduler

start_scheduler()   # Starts once per app process, cached


# UI

st.markdown("""
<style>
  /* Overall background */
  .stApp { background-color: #0a0a0f; }
  section[data-testid="stSidebar"] { display: none; }

  /* Metric cards */
  [data-testid="metric-container"] {
    background: #13131a;
    border: 1px solid #1e1e2e;
    border-radius: 12px;
    padding: 16px !important;
  }

  /* Form inputs */
  .stTextInput input, .stDateInput input, .stTimeInput input {
    background-color: #13131a !important;
    border-color: #1e1e2e !important;
    color: #e8e8f0 !important;
    border-radius: 8px !important;
  }

  /* Primary button */
  .stButton > button[kind="primary"] {
    background: #7c6aff;
    border: none;
    border-radius: 8px;
    font-weight: 700;
    width: 100%;
    padding: 10px;
  }
  .stButton > button[kind="primary"]:hover { opacity: 0.85; }

  /* Secondary button */
  .stButton > button[kind="secondary"] {
    background: transparent;
    border: 1px solid #1e1e2e;
    color: #25d366;
    border-radius: 8px;
    width: 100%;
  }

  /* Divider */
  hr { border-color: #1e1e2e; }

  /* Dataframe */
  .stDataFrame { border: 1px solid #1e1e2e; border-radius: 12px; overflow: hidden; }
</style>
""", unsafe_allow_html=True)


# Header

st.markdown("## Appointment Reminders")
st.caption("Dashboard to manage appointments and send WhatsApp reminders automatically.")
st.divider()


# Layout

left, right = st.columns([1, 2], gap="large")


# Booking Form

with left:
    st.subheader("📅 New Appointment")

    with st.form("booking_form", clear_on_submit=True):
        name  = st.text_input("Customer Name", placeholder="e.g. Priya Sharma")
        phone = st.text_input(
            "WhatsApp Phone Number",
            placeholder="+91XXXXXXXXXX",
            help="Include country code, e.g. +91 for India",
        )

        col_d, col_t = st.columns(2)
        with col_d:
            appt_date = st.date_input(
                "Date",
                value=datetime.now(IST).date() + timedelta(days=1),
                min_value=datetime.now(IST).date(),
            )
        with col_t:
            appt_time = st.time_input(
                "Time",
                value=datetime.now(IST).replace(minute=0, second=0).time(),
                step=900,   # 15-minute steps
            )

        submitted = st.form_submit_button("✉️ Book & Send WhatsApp", type="primary")

    if submitted:
        if not name or not phone:
            st.error("Please fill in all fields.")
        elif not phone.startswith("+"):
            st.error("Phone number must start with + and country code, e.g. +91...")
        else:
            appt_dt = datetime(
                appt_date.year, appt_date.month, appt_date.day,
                appt_time.hour, appt_time.minute,
                tzinfo=IST,
            )
            with st.spinner("Saving & sending WhatsApp..."):
                saved = save_appointment(name, phone, appt_dt)
                sid   = send_confirmation(name, phone, appt_dt)

            if "ERROR" in str(sid):
                st.warning(f"Saved ✅ but WhatsApp failed: {sid}")
            else:
                st.success(f"✅ Booked & WhatsApp sent! (SID: `{sid}`)")
            st.rerun()   # Refresh dashboard immediately

    st.divider()

    # Manual reminder trigger
    st.subheader("🔔 Reminder Trigger")
    st.caption("Sends reminders for all appointments within the next 60 minutes.")
    if st.button("⏰ Send Pending Reminders Now", type="secondary"):
        with st.spinner("Checking for upcoming appointments..."):
            check_and_send_reminders()
        st.success("Done! Reminders processed.")
        st.rerun()


# Dashboard 

with right:
    col_title, col_refresh = st.columns([4, 1])
    with col_title:
        st.subheader("📋 All Appointments")
    with col_refresh:
        st.write("")  # vertical align
        if st.button("↻ Refresh"):
            st.rerun()

    df = fetch_appointments()

    if df.empty:
        st.info("No appointments yet. Book one on the left!")
    else:
        now_utc = datetime.now(timezone.utc)

        # Stats
        total    = len(df)
        upcoming = len(df[df["appointment_time"] > now_utc])
        reminded = len(df[df["reminder_sent"] == True])

        m1, m2, m3 = st.columns(3)
        m1.metric("Total",    total)
        m2.metric("Upcoming", upcoming)
        m3.metric("Reminded", reminded)

        st.divider()

        display = df.copy()
        display["Appointment Time"] = display["appointment_time"].dt.tz_convert(IST).dt.strftime("%d %b %Y, %I:%M %p")
        display["Booked At"]        = display["created_at"].dt.tz_convert(IST).dt.strftime("%d %b, %I:%M %p")
        display["Reminder Sent"]    = display["reminder_sent"].map({True: "✅ Yes", False: "⏳ No"})
        display["Status"]           = display["status"].str.capitalize()

        display = display.rename(columns={
            "customer_name": "Customer",
            "phone_number":  "Phone",
        })

        st.dataframe(
            display[["Customer", "Phone", "Appointment Time", "Status", "Reminder Sent", "Booked At"]],
            width='stretch',
            hide_index=True,
        )

        soon = df[
            (df["appointment_time"] > now_utc) &
            (df["appointment_time"] <= now_utc + timedelta(hours=1)) &
            (df["reminder_sent"] == False)
        ]
        if not soon.empty:
            st.warning(
                f"⚠️ **{len(soon)} appointment(s)** in the next 60 minutes haven't been reminded yet. "
                f"Click **Send Pending Reminders Now** to notify them."
            )