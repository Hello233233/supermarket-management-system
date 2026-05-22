(() => {
  const wrappers = document.querySelectorAll("[data-search-wrapper]");
  if (!wrappers.length) return;

  wrappers.forEach((wrapper) => {
    const input = wrapper.querySelector("[data-search-target]");
    const clearButton = wrapper.querySelector("[data-search-clear]");
    if (!input) return;

    const sync = () => {
      const hasValue = Boolean(input.value);
      wrapper.classList.toggle("search-input--has-value", hasValue);
      if (clearButton) {
        clearButton.hidden = !hasValue;
      }
    };

    if (clearButton) {
      clearButton.addEventListener("click", () => {
        input.value = "";
        sync();
        input.focus();
      });
    }

    input.addEventListener("input", sync);

    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();

      const params = new URLSearchParams(window.location.search);
      const name = input.getAttribute("name");
      const value = input.value;

      if (value) {
        params.set(name, value);
      } else {
        params.delete(name);
      }
      params.delete("page");

      const query = params.toString();
      window.location = window.location.pathname + (query ? "?" + query : "");
    });

    sync();
  });
})();
