const eye = document.querySelector("#eye");
eye?.addEventListener("click", () => {
  const field = document.querySelector("#password");
  field.type = field.type === "password" ? "text" : "password";
  eye.setAttribute(
    "aria-label",
    field.type === "text" ? "پنهان کردن رمز" : "نمایش رمز عبور",
  );
});
document
  .querySelector("#print")
  ?.addEventListener("click", () => window.print());
const gps = document.querySelector("#gps");
gps?.addEventListener("submit", (event) => {
  event.preventDefault();
  const button = gps.querySelector("button");
  const notice = document.querySelector("#notice");
  const fail = (msg) => {
    notice.textContent = msg;
    button.disabled = false;
  };
  if (button.disabled) return;
  if (!navigator.onLine) return fail("اتصال اینترنت را بررسی کنید.");
  if (!navigator.geolocation)
    return fail("موقعیت در دسترس نیست. اتصال امن را بررسی کنید.");
  button.disabled = true;
  notice.textContent = "اجازهٔ دسترسی به مکان را در مرورگر تأیید کنید…";
  let expired = false;
  const deadline = setTimeout(() => {
    expired = true;
    fail("مجوز یا موقعیت دریافت نشد. دوباره تلاش کنید.");
  }, 25000);
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      if (expired) return;
      clearTimeout(deadline);
      if (!navigator.onLine) return fail("ارتباط قطع است. دوباره تلاش کنید.");
      for (const [name, value] of Object.entries({
        lat: coords.latitude,
        lon: coords.longitude,
        accuracy: coords.accuracy,
      })) {
        const input = document.createElement("input");
        Object.assign(input, { type: "hidden", name, value });
        gps.append(input);
      }
      notice.textContent = `دقت: ${Math.ceil(coords.accuracy)} متر · در حال ارسال…`;
      gps.submit();
    },
    (err) => {
      if (expired) return;
      clearTimeout(deadline);
      fail(
        err.code === 1
          ? "مجوز مکان را در مرورگر فعال کنید."
          : "موقعیت دریافت نشد. دوباره تلاش کنید.",
      );
    },
    { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
  );
});
document.querySelectorAll(".filters input[type=date]").forEach((field) =>
  field.addEventListener("change", () => {
    document.querySelector("#period").value = "custom";
  }),
);
