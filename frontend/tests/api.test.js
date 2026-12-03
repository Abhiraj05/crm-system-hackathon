jest.mock("axios", () => {
  const mockRequest = jest.fn();
  const axios = {
    create: jest.fn(() => ({ request: mockRequest })),
    isAxiosError: jest.fn((error) => error?.isAxiosError === true),
    mockRequest,
  };
  return { __esModule: true, default: axios };
});

import axios from "axios";
import { request } from "../services/api";

describe("API request helper", () => {
  beforeEach(() => {
    axios.mockRequest.mockReset();
  });

  it("sends the bearer token and request data through Axios", async () => {
    window.localStorage.setItem("crm-token", "test-token");
    axios.mockRequest.mockResolvedValue({
      status: 200,
      data: { status: "ok" },
    });

    const data = { question: "Summarize orders" };
    await expect(request("/ai/ask", { method: "POST", data })).resolves.toEqual({ status: "ok" });
    expect(axios.mockRequest).toHaveBeenCalledWith({
      url: "/ai/ask",
      method: "POST",
      data,
      headers: { Authorization: "Bearer test-token" },
    });
    window.localStorage.clear();
  });

  it("surfaces API errors to the caller", async () => {
    axios.mockRequest.mockRejectedValue({
      isAxiosError: true,
      message: "Request failed with status code 503",
      response: { status: 503, data: { detail: "Integration unavailable" } },
    });
    await expect(request("/sync/orders")).rejects.toThrow("Integration unavailable");
  });

  it("returns null for successful no-content responses", async () => {
    axios.mockRequest.mockResolvedValue({ status: 204, data: "" });
    await expect(request("/customers/1", { method: "DELETE" })).resolves.toBeNull();
  });
});

