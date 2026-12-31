import { describe, expect, it } from "vitest";

import {
  daysBetween,
  formatClock,
  formatDate,
  formatMoney,
  formatMoneyRange,
  formatMonth,
  plural,
} from "./format";

describe("formatMoney", () => {
  it("uses lakh grouping for rupees, with no decimals", () => {
    expect(formatMoney(124500)).toBe("₹1,24,500");
    expect(formatMoney(90000, "INR")).toBe("₹90,000");
    expect(formatMoney(12345678.6)).toBe("₹1,23,45,679");
  });

  it("formats other currencies with their symbol", () => {
    expect(formatMoney(1500, "USD")).toBe("$1,500");
  });
});

describe("dates", () => {
  it("formats a day the way the design writes it", () => {
    expect(formatDate("2027-02-13")).toBe("Sat, 13 Feb");
  });

  it("formats a month", () => {
    expect(formatMonth("2027-03")).toBe("March 2027");
  });

  it("counts days inclusively, across months", () => {
    expect(daysBetween("2027-02-13", "2027-02-17")).toBe(5);
    expect(daysBetween("2027-01-30", "2027-02-02")).toBe(4);
    expect(daysBetween("2027-03-01", "2027-03-01")).toBe(1);
  });
});

it("pluralises", () => {
  expect(plural(1, "adult")).toBe("1 adult");
  expect(plural(3, "child", "children")).toBe("3 children");
});

describe("formatClock", () => {
  it("uses 12-hour time with am and pm", () => {
    expect(formatClock("07:30")).toBe("7:30 am");
    expect(formatClock("12:00")).toBe("12:00 pm");
    expect(formatClock("13:05")).toBe("1:05 pm");
    expect(formatClock("00:00")).toBe("12:00 am");
    expect(formatClock("24:00")).toBe("12:00 am");
  });
});

describe("formatMoneyRange", () => {
  it("shows one amount when both ends match", () => {
    expect(formatMoneyRange(500, 500)).toBe("₹500");
    expect(formatMoneyRange(55870, 151200)).toBe("₹55,870 to ₹1,51,200");
  });
});
