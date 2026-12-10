const form = document.querySelector("#auth");
const mode = document.querySelector("#mode");
const button = document.querySelector("#submit");
const password = document.querySelector("#password");
const message = document.querySelector("#message");
mode.onchange = () => {
  document.querySelector("#email-label").hidden = mode.value !== "register";
  const email = document.querySelector("#register-email");
  email.disabled = mode.value !== "register"; email.required = !email.disabled;
  button.textContent = mode.value === "register" ? "Create account" : "Sign in";
  password.autocomplete = mode.value === "register" ? "new-password" : "current-password";
  message.textContent = mode.value === "register" ? "Choose a password with at least 10 characters." : "";
};
form.onsubmit = async e => {
  e.preventDefault();
  button.disabled = true;
  const register = mode.value === "register";
  const data = {username: document.querySelector("#username").value.trim(), password: password.value};
  if (register) data.email = document.querySelector("#register-email").value.trim();
  else data.role = mode.value;
  try {
    const response = await fetch(register ? "/api/register" : "/api/login", {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.message);
    if (register) {
      mode.value = "user"; mode.onchange(); message.textContent = result.message;
      password.value = ""; password.focus();
    } else location.replace("/");
  } catch (err) { message.textContent = err.message; }
  finally { button.disabled = false; }
};
