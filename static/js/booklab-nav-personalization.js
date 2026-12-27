(function () {
    'use strict';

    var STORAGE_PREFIX = 'booklab.navigation.v1.';

    function readUsage(userKey) {
        try {
            var value = JSON.parse(localStorage.getItem(STORAGE_PREFIX + userKey) || '{}');
            return value && typeof value === 'object' ? value : {};
        } catch (error) {
            return {};
        }
    }

    function writeUsage(userKey, usage) {
        try {
            localStorage.setItem(STORAGE_PREFIX + userKey, JSON.stringify(usage));
        } catch (error) {
            // Navigation remains usable when storage is disabled or full.
        }
    }

    function rankNavigation(list) {
        var userKey = list.getAttribute('data-user-key');
        if (!userKey || userKey === 'guest') return;

        var usage = readUsage(userKey);
        var links = Array.prototype.slice.call(list.querySelectorAll('[data-nav-key]'))
            .filter(function (link) {
                return link.closest('[data-personalized-nav]') === list;
            });
        links.sort(function (left, right) {
            var leftCount = Number((usage[left.getAttribute('data-nav-key')] || {}).count || 0);
            var rightCount = Number((usage[right.getAttribute('data-nav-key')] || {}).count || 0);
            return rightCount - leftCount;
        });

        links.forEach(function (link) {
            list.appendChild(link.closest('li') || link);
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        var navLists = document.querySelectorAll('[data-personalized-nav]');
        navLists.forEach(rankNavigation);

        document.querySelectorAll('[data-personalized-nav] [data-nav-key]').forEach(function (link) {
            link.addEventListener('click', function () {
                var list = link.closest('[data-personalized-nav]');
                if (!list) return;
                var userKey = list.getAttribute('data-user-key');
                if (!userKey || userKey === 'guest') return;

                var usage = readUsage(userKey);
                var key = link.getAttribute('data-nav-key');
                var item = usage[key] || { count: 0 };
                item.count = Math.min(Number(item.count || 0) + 1, 1000);
                item.lastUsed = Date.now();
                usage[key] = item;
                writeUsage(userKey, usage);
            });
        });

        document.querySelectorAll('[data-nav-reset]').forEach(function (button) {
            button.addEventListener('click', function () {
                var userKey = document.querySelector('[data-personalized-nav]')?.getAttribute('data-user-key');
                if (!userKey || userKey === 'guest') return;
                try {
                    localStorage.removeItem(STORAGE_PREFIX + userKey);
                } catch (error) {
                    // Nothing else to clear.
                }
                window.location.reload();
            });
        });
    });
})();
