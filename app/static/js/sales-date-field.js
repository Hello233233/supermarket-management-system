(() => {
  const MONTH_LABELS = [
    "01月",
    "02月",
    "03月",
    "04月",
    "05月",
    "06月",
    "07月",
    "08月",
    "09月",
    "10月",
    "11月",
    "12月",
  ];

  const clampDay = (year, monthIndex, day) => {
    const maxDay = new Date(year, monthIndex + 1, 0).getDate();
    return Math.min(day, maxDay);
  };

  const formatDisplay = (digits) => {
    const year = digits.slice(0, 4);
    const month = digits.slice(4, 6);
    const day = digits.slice(6, 8);
    return `${year || "年"}/${month || "月"}/${day || "日"}`;
  };

  const parseDigits = (value) => value.replace(/\D/g, "").slice(0, 8);

  const completeDigits = (digits) => {
    if (digits.length < 4) {
      return digits;
    }

    const year = digits.slice(0, 4);
    let month = digits.slice(4, 6);
    let day = digits.slice(6, 8);

    if (!month) {
      month = "01";
    } else if (month.length === 1) {
      month = month.padStart(2, "0");
    }

    if (!day) {
      day = "01";
    } else if (day.length === 1) {
      day = day.padStart(2, "0");
    }

    return `${year}${month}${day}`;
  };

  const parseFullDate = (value) => {
    const match = value.match(/^(\d{4})\/(\d{2})\/(\d{2})$/);
    if (!match) {
      return null;
    }

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const date = new Date(year, month - 1, day);

    if (
      date.getFullYear() !== year ||
      date.getMonth() !== month - 1 ||
      date.getDate() !== day
    ) {
      return null;
    }

    return date;
  };

  class SalesDateField {
    constructor(container) {
      this.container = container;
      this.input = container.querySelector("[data-date-input]");
      this.toggle = container.querySelector("[data-date-toggle]");
      this.panel = container.querySelector("[data-date-panel]");
      this.prevYearButton = container.querySelector("[data-date-prev-year]");
      this.nextYearButton = container.querySelector("[data-date-next-year]");
      this.prevMonthButton = container.querySelector("[data-date-prev-month]");
      this.nextMonthButton = container.querySelector("[data-date-next-month]");
      this.currentYearButton = container.querySelector("[data-date-current-year]");
      this.currentMonthButton = container.querySelector("[data-date-current-month]");
      this.days = container.querySelector("[data-date-days]");
      this.errorTarget = container.parentElement.querySelector("[data-date-error]");
      this.fieldLabel = this.input.dataset.dateLabel || "日期";

      this.today = new Date();
      this.today.setHours(0, 0, 0, 0);
      this.maxDateType = container.dataset.maxDate || null;
      if (this.maxDateType === "today") {
        this.maxDate = new Date(this.today);
      } else if (this.maxDateType === "today-plus-1-year") {
        this.maxDate = this._computeOneYearLater();
      } else {
        this.maxDate = null;
      }
      this.viewDate = this.parseInputDate() || new Date(this.today);
      this.selectedDate = this.parseInputDate();
      this.isOpen = false;

      this.syncInputDisplay(false);
      this.syncViewFromInput();
      this.syncValidation();
      this.render();
      this.bindEvents();
    }

    bindEvents() {
      this.input.addEventListener("focus", () => {
        this.open();
      });

      this.input.addEventListener("click", () => {
        this.open();
      });

      this.input.addEventListener("input", () => {
        const digits = parseDigits(this.input.value);
        this.input.dataset.digits = digits;
        this.syncInputDisplay(true);
        this.syncViewFromDigits(digits);
        this.syncValidation();
        this.render();
        this.open();
      });

      this.input.addEventListener("blur", () => {
        window.setTimeout(() => {
          if (!this.container.contains(document.activeElement)) {
            this.close();
          }
        }, 0);
      });

      this.input.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") {
          return;
        }

        event.preventDefault();
        this.completeInput();
        this.open();
      });

      this.toggle.addEventListener("click", (event) => {
        event.preventDefault();
        if (this.isOpen) {
          this.close();
          return;
        }
        this.open();
        this.input.focus();
      });

      this.prevYearButton.addEventListener("click", () => {
        this.viewDate.setFullYear(this.viewDate.getFullYear() - 1);
        this.render();
      });

      this.nextYearButton.addEventListener("click", () => {
        const nextYear = new Date(this.viewDate);
        nextYear.setFullYear(this.viewDate.getFullYear() + 1);
        if (this.maxDate && nextYear.getFullYear() > this.maxDate.getFullYear()) {
          return;
        }
        this.viewDate = nextYear;
        this.render();
      });

      this.prevMonthButton.addEventListener("click", () => {
        this.viewDate = new Date(this.viewDate.getFullYear(), this.viewDate.getMonth() - 1, 1);
        this.render();
      });

      this.nextMonthButton.addEventListener("click", () => {
        const nextMonth = new Date(this.viewDate.getFullYear(), this.viewDate.getMonth() + 1, 1);
        if (this.maxDate && this.compareMonth(nextMonth, this.maxDate) > 0) {
          return;
        }
        this.viewDate = nextMonth;
        this.render();
      });

      document.addEventListener("mousedown", (event) => {
        if (!this.container.contains(event.target)) {
          this.close();
        }
      });
    }

    open() {
      this.isOpen = true;
      this.panel.hidden = false;
      this.syncViewFromInput();
      this.render();
    }

    close() {
      this.isOpen = false;
      this.panel.hidden = true;
    }

    parseInputDate() {
      return parseFullDate(this.input.value.trim());
    }

    syncInputDisplay(keepPartial) {
      const digits = this.input.dataset.digits ?? parseDigits(this.input.value);
      this.input.dataset.digits = digits;

      if (!digits && !keepPartial && !this.input.matches(":focus")) {
        this.input.value = "";
        return;
      }

      this.input.value = digits ? formatDisplay(digits) : "";
    }

    syncViewFromInput() {
      const parsed = this.parseInputDate();
      if (parsed) {
        this.selectedDate = parsed;
        this.viewDate = new Date(parsed);
        this.input.dataset.digits = [
          parsed.getFullYear(),
          String(parsed.getMonth() + 1).padStart(2, "0"),
          String(parsed.getDate()).padStart(2, "0"),
        ].join("");
        this.syncInputDisplay(true);
        return;
      }

      const digits = this.input.dataset.digits ?? parseDigits(this.input.value);
      if (digits) {
        this.syncViewFromDigits(digits);
      } else {
        this.selectedDate = null;
        this.viewDate = new Date(this.today);
      }
    }

    syncViewFromDigits(digits) {
      const nextViewDate = new Date(this.viewDate || this.today);
      const year = digits.slice(0, 4);
      const month = digits.slice(4, 6);
      const day = digits.slice(6, 8);

      if (year.length === 4) {
        nextViewDate.setFullYear(Number(year));
      }

      if (month.length >= 1) {
        const numericMonth = Number(month);
        if (numericMonth >= 1 && numericMonth <= 12) {
          nextViewDate.setMonth(numericMonth - 1);
        }
      }

      if (day.length >= 1) {
        const numericDay = Number(day);
        if (numericDay >= 1 && numericDay <= 31) {
          nextViewDate.setDate(
            clampDay(nextViewDate.getFullYear(), nextViewDate.getMonth(), numericDay)
          );
        }
      }

      this.viewDate = nextViewDate;
      this.selectedDate = parseFullDate(formatDisplay(digits)) || this.selectedDate;
    }

    completeInput() {
      const currentDigits = this.input.dataset.digits ?? parseDigits(this.input.value);
      const completedDigits = completeDigits(currentDigits);

      if (completedDigits.length < 8) {
        return;
      }

      this.input.dataset.digits = completedDigits;
      this.syncInputDisplay(true);
      this.syncViewFromDigits(completedDigits);
      this.syncValidation();
      this.render();
    }

    selectDate(date) {
      if (this.maxDate && date.getTime() > this.maxDate.getTime()) {
        return;
      }

      this.selectedDate = new Date(date);
      this.viewDate = new Date(date);
      const formatted = [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0"),
      ].join("/");
      this.input.value = formatted;
      this.input.dataset.digits = formatted.replace(/\D/g, "");
      this.syncValidation();
      this.render();
      this.close();
    }

    render() {
      this.currentYearButton.textContent = `${this.viewDate.getFullYear()}年`;
      this.currentMonthButton.textContent = MONTH_LABELS[this.viewDate.getMonth()];
      this.nextYearButton.disabled = Boolean(
        this.maxDate && this.viewDate.getFullYear() >= this.maxDate.getFullYear()
      );
      this.nextMonthButton.disabled = Boolean(
        this.maxDate && this.compareMonth(this.viewDate, this.maxDate) >= 0
      );
      this.renderDays();
    }

    renderDays() {
      this.days.innerHTML = "";
      const viewYear = this.viewDate.getFullYear();
      const viewMonth = this.viewDate.getMonth();
      const firstDay = new Date(viewYear, viewMonth, 1);
      const startDay = firstDay.getDay();

      for (let index = 0; index < 42; index += 1) {
        const date = new Date(viewYear, viewMonth, index - startDay + 1);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "sales-date-field__day";
        button.textContent = String(date.getDate());
        const isFutureDate = Boolean(this.maxDate && date.getTime() > this.maxDate.getTime());

        if (date.getMonth() !== viewMonth) {
          button.classList.add("is-outside");
        }

        if (date.getTime() === this.today.getTime()) {
          button.classList.add("is-today");
        }

        if (
          this.selectedDate &&
          date.getFullYear() === this.selectedDate.getFullYear() &&
          date.getMonth() === this.selectedDate.getMonth() &&
          date.getDate() === this.selectedDate.getDate()
        ) {
          button.classList.add("is-selected");
        }

        if (isFutureDate) {
          button.classList.add("is-disabled");
          button.disabled = true;
        }

        button.addEventListener("click", () => {
          this.selectDate(date);
        });

        this.days.append(button);
      }
    }

    compareMonth(leftDate, rightDate) {
      return (
        (leftDate.getFullYear() - rightDate.getFullYear()) * 12 +
        (leftDate.getMonth() - rightDate.getMonth())
      );
    }

    _computeOneYearLater() {
      const oneYearLater = new Date(
        this.today.getFullYear() + 1,
        this.today.getMonth(),
        this.today.getDate(),
      );
      if (oneYearLater.getMonth() !== this.today.getMonth()) {
        oneYearLater.setDate(0);
      }
      return oneYearLater;
    }

    syncValidation() {
      if (!this.maxDate) {
        return;
      }

      const parsed = this.parseInputDate();
      const maxText = [
        this.maxDate.getFullYear(),
        String(this.maxDate.getMonth() + 1).padStart(2, "0"),
        String(this.maxDate.getDate()).padStart(2, "0"),
      ].join("/");

      if (parsed && parsed.getTime() > this.maxDate.getTime()) {
        const formatMap = {
          today: `不能晚于今天（${maxText}）。`,
          "today-plus-1-year": `不能超过一年后（${maxText}）。`,
        };
        const suffix = formatMap[this.maxDateType] || `不能晚于今天（${maxText}）。`;
        const message = `${this.fieldLabel}${suffix}`;
        this.input.classList.add("is-invalid");
        if (this.errorTarget) {
          this.errorTarget.hidden = false;
          this.errorTarget.textContent = message;
        }
        return;
      }

      this.input.classList.remove("is-invalid");
      if (this.errorTarget) {
        this.errorTarget.hidden = true;
        this.errorTarget.textContent = "";
      }
    }
  }

  const instances = [];

  document.querySelectorAll("[data-date-field]").forEach((field) => {
    instances.push(new SalesDateField(field));
  });

  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      instances
        .filter((instance) => form.contains(instance.input))
        .forEach((instance) => {
          instance.completeInput();
        });

      const invalidInput = form.querySelector(".sales-date-field__input.is-invalid");
      if (!invalidInput) {
        return;
      }

      event.preventDefault();
      invalidInput.focus();
    });
  });
})();
