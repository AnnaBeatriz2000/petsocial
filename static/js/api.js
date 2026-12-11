(() => {
  const getCookie = name => {
    const cookie = document.cookie
      .split("; ")
      .find(value => value.startsWith(`${name}=`));
    return cookie ? decodeURIComponent(cookie.split("=").slice(1).join("=")) : "";
  };

  window.apiRequest = async (url, options = {}) => {
    const method = options.method || "GET";
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    const body = options.body;
    let requestBody = body;

    if (body && !(body instanceof FormData) && typeof body !== "string") {
      headers["Content-Type"] = "application/json";
      requestBody = JSON.stringify(body);
    }

    if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase())) {
      const csrfToken = getCookie("csrftoken");
      if (csrfToken) headers["X-CSRFToken"] = csrfToken;
    }

    const response = await fetch(url, {
      ...options,
      method,
      headers,
      body: requestBody,
      credentials: "same-origin",
    });
    const payload = response.status === 204 ? {} : await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Não foi possível concluir a operação.");
    }
    return payload;
  };

  window.escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, character => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
})();
