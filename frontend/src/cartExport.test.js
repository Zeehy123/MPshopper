import test from "node:test";
import assert from "node:assert/strict";
import { cartFilename, cartToCsv, cartToText, csvCell } from "./cartExport.js";

const cart = {
  store_name: "Shoprite",
  budget: 20000,
  total: 13500,
  items: [
    { product_name: "Rice (Ofada)", product_unit: "bag", quantity: 2, price_paid: 5000, line_total: 10000, checked: true },
    { product_name: 'Milk, "full cream"', product_unit: "carton", quantity: 1.5, price_paid: 2333.33, line_total: 3500, checked: false },
  ],
};
const day = new Date("2026-12-14T10:00:00Z");

test("the text list is a checklist with the store, budget and total", () => {
  const text = cartToText(cart, { date: day });
  assert.match(text, /Store: Shoprite/);
  assert.match(text, /Budget: 20000\.00/);
  assert.match(text, /\[x\] Rice \(Ofada\) - 2 bag @ 5000\.00 = 10000\.00/);
  assert.match(text, /\[ \] Milk, "full cream" - 1\.5 carton/);
  assert.match(text, /Total: 13500\.00/);
});

test("the text list leaves out the store and budget when there are none", () => {
  const text = cartToText({ ...cart, store_name: null, budget: null }, { date: day });
  assert.doesNotMatch(text, /Store:/);
  assert.doesNotMatch(text, /Budget:/);
});

test("the CSV has a header, one row per item and a total", () => {
  const lines = cartToCsv(cart).trim().split("\r\n");
  assert.equal(lines[0], "Item,Unit,Quantity,Price,Line total,Bought");
  assert.equal(lines[1], "Rice (Ofada),bag,2,5000.00,10000.00,yes");
  assert.equal(lines[2], '"Milk, ""full cream""",carton,1.5,2333.33,3500.00,no');
  assert.equal(lines[3], "Total,,,,13500.00,");
});

test("text that looks like a spreadsheet formula is made harmless", () => {
  assert.equal(csvCell("=HYPERLINK(\"http://evil\")"), "\"'=HYPERLINK(\"\"http://evil\"\")\"");
  assert.equal(csvCell("+1"), "'+1");
  assert.equal(csvCell("@sum"), "'@sum");
  assert.equal(csvCell("Rice"), "Rice");
});

test("an empty cart still gives a valid file", () => {
  const csv = cartToCsv({ items: [], total: 0 });
  assert.equal(csv.trim().split("\r\n").length, 2);
});

test("the filename carries the date", () => {
  assert.equal(cartFilename("csv", day), "shopping-list-2026-12-14.csv");
});
