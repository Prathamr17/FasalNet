import { act } from "react";
import { createRoot } from "react-dom/client";
import RiskAssessor from "./components/farmer/RiskAssessor";
import StorageUpdateForm from "./components/operator/StorageUpdateForm";
import BookingCard from "./components/operator/BookingCard";
import DeliveryBoyPage from "./pages/delivery/DeliveryBoyPage";
import BookingsPage from "./pages/BookingsPage";
import { bookingAPI, deliveryAPI, farmerAPI, operatorAPI } from "./services/api";

jest.mock("./services/api", () => ({
  bookingAPI: { list: jest.fn(), approve: jest.fn() },
  deliveryAPI: { getMyDeliveries: jest.fn(), updateStatus: jest.fn() },
  farmerAPI: { predictRisk: jest.fn() },
  operatorAPI: { updateStorage: jest.fn() },
}));
jest.mock("react-i18next", () => {
  const en = require("./i18n/en.json");
  const lookup = (key, fallbackOrOpts) => {
    const val = key.split(".").reduce((acc, part) => (acc && acc[part] !== undefined ? acc[part] : undefined), en);
    if (typeof val === "string") return val;
    if (typeof fallbackOrOpts === "string") return fallbackOrOpts;
    if (fallbackOrOpts && typeof fallbackOrOpts.defaultValue === "string") return fallbackOrOpts.defaultValue;
    return key;
  };
  return {
    initReactI18next: { type: "3rdParty", init: () => {} },
    useTranslation: () => ({ t: lookup, i18n: { language: "en", resolvedLanguage: "en" } }),
  };
});
jest.mock("./components/ui/Reveal", () => ({ children }) => children);

let container;
let root;

beforeEach(() => {
  global.IS_REACT_ACT_ENVIRONMENT = true;
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
  jest.useRealTimers();
  delete global.IS_REACT_ACT_ENVIRONMENT;
});

test("risk assessment submits the spoilage fields and labels its controls", async () => {
  const onResult = jest.fn();
  farmerAPI.predictRisk.mockResolvedValue({ data: { risk_level: "SAFE" } });

  await act(async () => root.render(<RiskAssessor onRiskResult={onResult} />));
  for (const label of container.querySelectorAll("label")) {
    expect(label.control).toBeTruthy();
  }
  await act(async () => {
    container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  });

  expect(farmerAPI.predictRisk).toHaveBeenCalledWith({
    crop_type: "tomato",
    harvest_age_hrs: 96,
    ambient_temp_c: 32,
    travel_time_hrs: 0,
  });
  expect(onResult).toHaveBeenCalledWith({ risk_level: "SAFE", quantity_kg: 500, crop_type: "tomato" });
});

test("weekly booking chart counts only current-week bookings", async () => {
  jest.useFakeTimers().setSystemTime(new Date(2026, 10, 25, 12));
  bookingAPI.list.mockResolvedValue({ data: { bookings: [
    { id: 1, status: "pending", created_at: new Date(2026, 10, 23, 12).toISOString() },
    { id: 2, status: "cancelled", created_at: new Date(2026, 10, 16, 12).toISOString() },
  ] } });

  await act(async () => root.render(<BookingsPage />));
  expect(container.querySelector('[role="img"]').getAttribute("aria-label"))
    .toBe("Booking activity this week. Mon 1, Tue 0, Wed 0, Thu 0, Fri 0, Sat 0, Sun 0");
});

test("storage update failures appear next to the labelled controls", async () => {
  operatorAPI.updateStorage.mockRejectedValue({ response: { data: { error: "Invalid capacity" } } });
  const storage = { id: 1, available_capacity_kg: 20, total_capacity_kg: 100, price_per_kg_per_day: 2, status: "available" };
  await act(async () => root.render(<StorageUpdateForm storage={storage} onUpdate={jest.fn()} />));
  for (const label of container.querySelectorAll("label")) {
    expect(label.control).toBeTruthy();
  }
  await act(async () => container.querySelector("button").click());
  expect(container.querySelector('[role="alert"]').textContent).toBe("Invalid capacity");
});

test("booking approval and delivery status failures appear inline", async () => {
  bookingAPI.approve.mockRejectedValue(new Error("request failed"));
  await act(async () => root.render(<BookingCard booking={{ id: 1, status: "pending" }} onUpdate={jest.fn()} />));
  const approve = [...container.querySelectorAll("button")].find(button => button.textContent.includes("Approve"));
  await act(async () => approve.click());
  expect(container.querySelector('[role="alert"]').textContent).toBe("Action failed");

  deliveryAPI.getMyDeliveries.mockResolvedValue({ data: { deliveries: [{ id: 1, status: "assigned" }] } });
  deliveryAPI.updateStatus.mockRejectedValue(new Error("request failed"));
  await act(async () => root.render(<DeliveryBoyPage />));
  const pickup = [...container.querySelectorAll("button")].find(button => button.textContent.includes("Picked Up"));
  await act(async () => pickup.click());
  expect(container.querySelector('[role="alert"]').textContent).toBe("Failed to update status");
});
