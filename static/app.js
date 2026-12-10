"use strict";
const el = id => document.getElementById(id);
const key = "campus-pass.bookings.v2." + document.body.dataset.account;
let eventId = 0;
const money = paise => new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR"}).format(paise/100);
let events = [], seatVersion = 0, weatherVersion = 0, bookingVersion = 0, busy = false;
let credentials = [];
try { credentials = JSON.parse(sessionStorage.getItem(key) || "[]"); } catch { /* In-memory fallback. */ }

async function api(path, options) {
  const response = await fetch("/api/" + path, options);
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.message || "Request failed."), {status: response.status});
  return data;
}
function report(error) { return error instanceof TypeError ? "Connection failed. Please retry." : error.message; }
function selected() { return document.querySelector('input[name="seat"]:checked'); }
function updateButton() { el("book").disabled = busy || !!el("email-form") || !selected(); }
function node(tag, value) { const n = document.createElement(tag); n.textContent = value; return n; }

async function loadSeats() {
  const version = ++seatVersion;
  el("availability").textContent = "";
  el("seats").textContent = "Loading seats…";
  updateButton();
  try {
    const {seats} = await api("events/" + eventId + "/seats");
    if (version !== seatVersion) return;
    el("availability").textContent = seats.filter(s => s.available).length + " of " + seats.length + " seats available";
    el("seats").replaceChildren();
    for (const seat of seats) {
      const label = document.createElement("label"), input = document.createElement("input");
      label.className = "seat";
      input.type = "radio"; input.name = "seat"; input.value = seat.seat_number;
      input.disabled = !seat.available;
      input.setAttribute("aria-label", "Seat " + seat.seat_number + (seat.available ? ", available" : ", booked"));
      const face = node("span", seat.seat_number);
      const state = node("small", seat.available ? "Open" : "Booked");
      input.onchange = () => {
        el("seats").querySelectorAll("input").forEach(r => {
          r.nextElementSibling.querySelector("small").textContent = r.checked ? "Selected" : r.disabled ? "Booked" : "Open";
        });
        updateButton();
      };
      face.append(state); label.append(input, face); el("seats").append(label);
    }
    if (!seats.some(s => s.available)) el("seats").append(node("p", "All seats are booked."));
  } catch (err) { if (version === seatVersion) el("seats").textContent = report(err); }
}
async function showEvent() {
  const event = events.find(e => e.id === Number(eventId));
  const version = ++weatherVersion;
  el("message").textContent = "";
  for (const field of ["title", "description", "date", "setting", "college", "address", "chief_guest", "guest_details"]) el(field).textContent = event[field];
  el("venue").textContent = event.venue + ", " + event.city;
  const photo = el("cover"), count = event.image_count;
  let index = 0;
  function showPhoto() {
    photo.hidden = !count;
    photo.parentElement.hidden = !count;
    if (count) {
      photo.src = "/api/events/" + event.id + "/images/" + index;
      photo.alt = event.title + " · photo " + (index + 1);
    } else photo.removeAttribute("src");
    el("gallery-controls").hidden = count < 2;
    el("slide").textContent = (index + 1) + " / " + count;
  }
  el("prev").onclick = () => { index = (index + count - 1) % count; showPhoto(); };
  el("next").onclick = () => { index = (index + 1) % count; showPhoto(); };
  showPhoto();
  el("price").textContent = money(event.price_paise);
  loadSeats();
  el("weather").textContent = event.setting === "Indoor" ? "" : "Loading forecast…";
  if (event.setting === "Indoor") return;
  try {
    const w = await api("events/" + event.id + "/forecast");
    if (version !== weatherVersion) return;
    if (w.status !== "available") { el("weather").textContent = "Forecast unavailable"; return; }
    const link = node("a", "Weather data by Open-Meteo");
    link.href = "https://open-meteo.com/";
    el("weather").replaceChildren(node("span", w.date + " · Rain probability " + w.rain_probability + "% · "), link);
  } catch { if (version === weatherVersion) el("weather").textContent = "Forecast unavailable"; }
}
async function renderBookings() {
  const version = ++bookingVersion;
  const records = await Promise.all(credentials.map(async ({reference, management_token}) => {
    const path = "bookings/" + encodeURIComponent(reference);
    const headers = {Authorization: "Bearer " + management_token};
    try {
      const b = await api(path, {headers});
      const box = node("article", ""); box.className = "record";
      const event = events.find(e => e.id === b.event_id);
      box.append(node("strong", (event?.title || "Event") + " · Seat " + b.seat_number),
        node("p", b.attendee_name + " · " + b.status + " · " + money(b.price_paise)), node("small", "Reference " + reference));
      if (b.status === "active") {
        const cancel = node("button", "Cancel booking");
        cancel.onclick = async () => {
          cancel.disabled = true;
          try {
            await api(path, {method:"DELETE", headers});
            el("message").textContent = "Booking cancelled. The seat is available again.";
            await Promise.all([loadSeats(), renderBookings()]);
          } catch (err) { cancel.disabled = false; el("message").textContent = report(err); }
        };
        box.append(node("br", ""), cancel);
      }
      return box;
    } catch (err) { return node("p", "Booking lookup: " + report(err)); }
  }));
  if (version === bookingVersion) el("mine").replaceChildren(...(records.length ? records : [node("p", "Your booked seats will appear here.")]));
}
el("form").onsubmit = async e => {
  e.preventDefault();
  if (busy || !!el("email-form") || !selected()) return;
  const name = el("name").value.trim();
  if (!name) { el("message").textContent = "Enter an attendee name."; return; }
  const payload = {event_id:Number(eventId), seat_number:Number(selected().value), attendee_name:name, expected_price_paise:events.find(e => e.id === eventId).price_paise};
  busy = true; updateButton(); lockNavigation(true);
  try {
    const b = await api("bookings", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    credentials.push({reference:b.reference, management_token:b.management_token});
    el("message").textContent = "Seat " + b.seat_number + " booked for " + b.attendee_name + ".";
    const mailNotice = {accepted:"Confirmation email submitted to the mail server.",failed:"Email could not be sent. Your seat is confirmed.",unconfigured:"Email delivery is not configured. Your seat is confirmed."};
    el("message").textContent += " " + mailNotice[b.email_status];
    try { sessionStorage.setItem(key, JSON.stringify(credentials)); }
    catch { el("message").textContent += " Browser storage unavailable. Keep this tab open to manage it."; }
    el("name").value = "";
    await Promise.all([renderBookings(), loadSeats()]);
  } catch (err) {
    el("message").textContent = report(err);
    if (err.status === 409) await loadSeats();
  } finally { busy = false; lockNavigation(false); updateButton(); }
};
el("refresh").onclick = loadSeats;
function lockNavigation(locked) {
  el("college-picker").disabled = locked;
  el("program-list").querySelectorAll("button").forEach(button => button.disabled = locked);
}
function collegeKey(value) { return value.trim().replace(/\s+/g," ").toLowerCase(); }
function listPrograms() {
  const group = events.filter(e => collegeKey(e.college) === el("college-picker").value);
  if (!group.length) return;
  const buttons = group.map(event => {
    const button = node("button", event.title);
    button.type = "button";
    button.onclick = () => {
      eventId = event.id;
      el("program-list").querySelectorAll("button").forEach(b => b.removeAttribute("aria-current"));
      button.setAttribute("aria-current","true"); showEvent();
    };
    return button;
  });
  el("program-list").replaceChildren(...buttons); buttons[0].click();
}
el("college-picker").onchange = listPrograms;
if (el("email-form")) el("email-form").onsubmit = async e => {
  e.preventDefault();
  try {
    await api("account/email", {method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({email:el("receipt-email").value.trim()})});
    location.reload();
  } catch (err) { el("message").textContent = report(err); }
};
async function start() {
  try {
    events = (await api("events")).events;
    const colleges = new Map(events.map(e => [collegeKey(e.college),e.college]));
    el("college-picker").replaceChildren(...Array.from(colleges, ([key,name]) => new Option(name,key)));
    if (events.length) listPrograms();
    else el("title").textContent = "No events available";
    const oldKey = "campus-pass.bookings.v1";
    const legacy = JSON.parse(sessionStorage.getItem(oldKey) || "[]");
    if (legacy.length) {
      const remaining = [];
      for (const item of legacy) {
        try {
          await api("bookings/" + encodeURIComponent(item.reference), {headers:{Authorization:"Bearer " + item.management_token}});
          if (!credentials.some(c => c.reference === item.reference)) credentials.push(item);
        } catch { remaining.push(item); }
      }
      sessionStorage.setItem(key, JSON.stringify(credentials));
      sessionStorage.setItem(oldKey, JSON.stringify(remaining));
    }
    await renderBookings();
  } catch (err) { el("message").textContent = report(err) + " Reload the page to retry."; }
}
start();
