const picker = document.querySelector("#program"), form = document.querySelector("#editor");
const save = document.querySelector("#save"), message = document.querySelector("#message");
let events = [], removeGallery = false, previewUrls = [];
const photos = document.querySelector("#photos");
const removeButton = document.querySelector("#remove-photos");
function preview(urls) {
  const box = document.querySelector("#preview");
  box.replaceChildren(...urls.map((url, index) => {
    const img = new Image(); img.src = url; img.alt = index ? "Event photo " + (index + 1) : "Event cover"; return img;
  }));
  removeButton.hidden = !urls.length;
}
function clearLocalPreview() {
  previewUrls.forEach(url => URL.revokeObjectURL(url)); previewUrls = [];
}
function validFiles(files) {
  return files.length <= 4 && files.every(file => file.size <= 2097152);
}
photos.onchange = () => {
  const files = Array.from(photos.files);
  const ok = validFiles(files);
  photos.setCustomValidity(ok ? "" : "Select up to four images, each up to 2 MiB.");
  if (!ok) { photos.reportValidity(); return; }
  if (!files.length) return;
  clearLocalPreview(); removeGallery = false;
  previewUrls = files.map(file => URL.createObjectURL(file)); preview(previewUrls);
};
removeButton.onclick = () => {
  photos.value = ""; photos.setCustomValidity(""); clearLocalPreview(); removeGallery = true; preview([]);
};
function encodePhoto(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(Error("Could not read the selected file."));
    reader.readAsDataURL(file);
  });
}
function display() {
  form.reset(); clearLocalPreview(); removeGallery = false; photos.setCustomValidity("");
  const current = events.find(e => String(e.id) === picker.value);
  if (current) for (const input of form.elements) {
    if (input.name === "price_rupees") input.value = (current.price_paise / 100).toFixed(2);
    else if (input.name) input.value = current[input.name];
  }
  preview(Array.from({length: current?.image_count || 0}, (_, i) => "/api/events/" + current.id + "/images/" + i));
  save.textContent = current ? "Save changes" : "Publish program";
}
async function load(id = "") {
  const response = await fetch("/api/events");
  if (!response.ok) throw Error("Could not load programs.");
  events = (await response.json()).events;
  picker.replaceChildren(new Option("New program", ""), ...events.map(e => new Option(e.title, e.id)));
  picker.value = String(id); display();
}
picker.onchange = () => { message.textContent = ""; display(); };
form.onsubmit = async e => {
  e.preventDefault(); save.disabled = true; picker.disabled = true;
  const data = Object.fromEntries(new FormData(form));
  data.price_paise = Math.round(Number(data.price_rupees) * 100);
  delete data.price_rupees;
  try {
    data.total_seats = Number(data.total_seats);
    if (photos.files.length) data.images = await Promise.all(Array.from(photos.files, encodePhoto));
    else if (removeGallery) data.images = [];
    const id = picker.value;
    const response = await fetch("/api/admin/programs" + (id ? "/" + id : ""), {
      method:id ? "PUT" : "POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.message);
    await load(result.event_id);
    message.textContent = id ? "Program updated." : "Program published with " + data.total_seats + " seats.";
  } catch (err) { message.textContent = err.message; }
  finally { save.disabled = false; picker.disabled = false; }
};
load().catch(err => { message.textContent = err.message; });
