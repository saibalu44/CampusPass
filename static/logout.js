document.getElementById("signout").onclick = async () => {
  try {
    const response = await fetch("/api/logout", {method:"POST", headers:{"Content-Type":"application/json"}, body:"{}"});
    if (response.ok) location.replace("/");
    else throw Error();
  } catch { alert("Could not sign out. Please try again."); }
};
