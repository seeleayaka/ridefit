const DEFAULT_API_BASE = "https://YOUR-RIDEFIT-API-DOMAIN";
const API_BASE_STORAGE_KEY = "ridefit.apiBase.v1";

function normalizeApiBase(value) {
  return String(value || "").trim().replace(/\/+$/, "");
}

function getApiBase() {
  const stored = wx.getStorageSync(API_BASE_STORAGE_KEY);
  return normalizeApiBase(stored || DEFAULT_API_BASE);
}

function setApiBase(value) {
  const normalized = normalizeApiBase(value);
  wx.setStorageSync(API_BASE_STORAGE_KEY, normalized);
  return normalized;
}

module.exports = {
  DEFAULT_API_BASE,
  API_BASE_STORAGE_KEY,
  getApiBase,
  normalizeApiBase,
  setApiBase
};
