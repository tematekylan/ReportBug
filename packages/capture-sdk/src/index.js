var ReportBug = {
  _config: null,
  _buffer: [],
  _flushTimer: null,

  init: function (config) {
    this._config = {
      projectKey: config.projectKey,
      endpoint: config.endpoint || "http://localhost:8000/ingest/capture",
      flushInterval: config.flushInterval || 5000,
    };
    this._patchConsole();
    this._patchErrors();
    this._patchFetch();
    this._scheduleFlush();
  },

  _push: function (type, payload) {
    this._buffer.push({
      type: type,
      payload: payload,
      timestamp: new Date().toISOString(),
    });
    if (this._buffer.length > 100) this._buffer.shift();
  },

  _patchConsole: function () {
    var self = this;
    ["log", "warn", "error", "info"].forEach(function (level) {
      var orig = console[level];
      console[level] = function () {
        var args = Array.prototype.slice.call(arguments).map(String);
        if (level === "error" || level === "warn") {
          self._push("console." + level, { message: args.join(" ") });
        }
        return orig.apply(console, arguments);
      };
    });
  },

  _patchErrors: function () {
    var self = this;
    window.addEventListener("error", function (e) {
      self._push("error", {
        message: e.message,
        filename: e.filename,
        lineno: e.lineno,
        colno: e.colno,
        stack: e.error && e.error.stack,
      });
    });
    window.addEventListener("unhandledrejection", function (e) {
      self._push("unhandledrejection", {
        reason: String(e.reason),
      });
    });
  },

  _patchFetch: function () {
    var self = this;
    var orig = window.fetch;
    window.fetch = function () {
      var url = arguments[0];
      var start = Date.now();
      return orig.apply(this, arguments).then(
        function (res) {
          if (!res.ok) {
            self._push("network", {
              url: String(url),
              status: res.status,
              duration: Date.now() - start,
            });
          }
          return res;
        },
        function (err) {
          self._push("network", {
            url: String(url),
            failed: true,
            error: String(err),
            duration: Date.now() - start,
          });
          throw err;
        }
      );
    };
  },

  _getSession: function () {
    var keys = [];
    try {
      for (var i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
    } catch (e) {}
    return {
      route: location.href,
      userAgent: navigator.userAgent,
      viewport: { width: innerWidth, height: innerHeight },
      localStorageKeys: keys,
      sessionStorageKeys: (function () {
        var sk = [];
        try {
          for (var j = 0; j < sessionStorage.length; j++) sk.push(sessionStorage.key(j));
        } catch (e2) {}
        return sk;
      })(),
      cookies: document.cookie
        ? document.cookie.split(";").map(function (c) {
            return c.split("=")[0].trim();
          })
        : [],
    };
  },

  _flush: function () {
    if (!this._config || this._buffer.length === 0) return;
    var payload = JSON.stringify({
      project_key: this._config.projectKey,
      events: this._buffer.splice(0),
      session: this._getSession(),
    });
    if (navigator.sendBeacon) {
      navigator.sendBeacon(this._config.endpoint, new Blob([payload], { type: "application/json" }));
    } else {
      fetch(this._config.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
        keepalive: true,
      });
    }
  },

  _scheduleFlush: function () {
    var self = this;
    setInterval(function () {
      self._flush();
    }, this._config.flushInterval);
  },
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = ReportBug;
}
