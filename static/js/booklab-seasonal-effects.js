/* Add future recurring celebration windows to SEASONAL_EVENTS. */
(function () {
    "use strict";

    var SEASONAL_EVENTS = [
        {
            id: "christmas-snow",
            start: { month: 12, day: 20 },
            end: { month: 1, day: 2 },
            className: "seasonal-snow-active"
        }
    ];

    function getActiveWindow(event, now) {
        var year = now.getFullYear();
        var wrapsYear = event.end.month < event.start.month ||
            (event.end.month === event.start.month && event.end.day < event.start.day);

        for (var startYear = year - 1; startYear <= year; startYear += 1) {
            var start = new Date(startYear, event.start.month - 1, event.start.day);
            var endYear = startYear + (wrapsYear ? 1 : 0);
            var end = new Date(endYear, event.end.month - 1, event.end.day + 1);
            if (now >= start && now < end) return { start: start, end: end };
        }
        return null;
    }

    function applySeasonalEffects() {
        var now = new Date();
        now.setHours(12, 0, 0, 0);

        SEASONAL_EVENTS.forEach(function (event) {
            var window = getActiveWindow(event, now);
            if (!window) return;

            var duration = window.end.getTime() - window.start.getTime();
            var elapsed = now.getTime() - window.start.getTime();
            var snowWidth = 12 + Math.min(1, elapsed / duration) * 30;

            document.querySelectorAll("[data-seasonal-logo]").forEach(function (logo) {
                logo.classList.add(event.className);
                logo.style.setProperty("--snow-width", snowWidth.toFixed(1) + "%");
                logo.setAttribute("data-seasonal-effect", event.id);

                if (!logo.querySelector(".seasonal-snowflake")) {
                    [8, 21, 48, 63, 79, 92].forEach(function (position, index) {
                        var flake = document.createElement("span");
                        flake.className = "seasonal-snowflake";
                        flake.setAttribute("aria-hidden", "true");
                        flake.style.setProperty("--snow-x", position + "%");
                        flake.style.setProperty("--snow-delay", (index * -0.53) + "s");
                        flake.style.setProperty("--snow-speed", (2.4 + (index % 3) * 0.45) + "s");
                        logo.appendChild(flake);
                    });
                }
            });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", applySeasonalEffects, { once: true });
    } else {
        applySeasonalEffects();
    }
})();
