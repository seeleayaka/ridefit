function requestJson({ url, method = "GET", data, timeout = 180000 }) {
  return new Promise((resolve, reject) => {
    wx.request({
      url,
      method,
      data,
      timeout,
      header: {
        "content-type": "application/json"
      },
      success(response) {
        const status = response.statusCode || 0;
        if (status >= 200 && status < 300) {
          resolve(response.data);
          return;
        }
        reject(new Error(`HTTP ${status}: ${formatErrorData(response.data)}`));
      },
      fail(error) {
        reject(new Error(error.errMsg || "network request failed"));
      }
    });
  });
}

function formatErrorData(data) {
  if (typeof data === "string") {
    return data;
  }
  if (data && typeof data === "object") {
    return data.detail || JSON.stringify(data);
  }
  return "unknown error";
}

module.exports = {
  requestJson
};
