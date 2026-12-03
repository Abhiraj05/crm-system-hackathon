import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";
const apiClient = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

/** Send an API request with shared authentication and error handling. */
export async function request(path, options = {}) {
  const token = typeof window !== "undefined" ? window.localStorage.getItem("crm-token") : null;
  try {
    // Apply common headers and preserve Axios status and payload handling.
    const response = await apiClient.request({
      url: path,
      method: options.method || "GET",
      data: options.data,
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
    return response.status === 204 ? null : response.data;
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;
    const detail = error.response?.data?.detail;
    throw new Error(typeof detail === "string" ? detail : error.message || "Request failed");
  }
}

