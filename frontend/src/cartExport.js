// Turns the cart into a file the person can print, share or open in a spreadsheet.
// Kept free of the browser (except downloadFile) so it can be tested.

const plain = (n) => Number(n).toFixed(2);
const qty = (n) => String(Number(n)); // 2.00 -> "2", 1.5 -> "1.5"

const longDate = (date) =>
  date.toLocaleDateString("en-NG", { day: "numeric", month: "long", year: "numeric" });

// a readable checklist
export function cartToText(cart, { formatMoney = plain, date = new Date() } = {}) {
  const lines = ["My Grocery Shopper - shopping list", `Date: ${longDate(date)}`];
  if (cart.store_name) lines.push(`Store: ${cart.store_name}`);
  if (cart.budget) lines.push(`Budget: ${formatMoney(cart.budget)}`);
  lines.push("");
  for (const i of cart.items) {
    lines.push(
      `[${i.checked ? "x" : " "}] ${i.product_name} - ${qty(i.quantity)} ${i.product_unit}` +
        ` @ ${formatMoney(i.price_paid)} = ${formatMoney(i.line_total)}`,
    );
  }
  lines.push("", `Total: ${formatMoney(cart.total)}`);
  return lines.join("\n") + "\n";
}

// A cell for a spreadsheet. Text that starts with = + - or @ would be run as a formula
// by Excel, so it gets a leading apostrophe; quotes, commas and line breaks are escaped.
export function csvCell(value) {
  let text = String(value ?? "");
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function cartToCsv(cart) {
  const rows = [["Item", "Unit", "Quantity", "Price", "Line total", "Bought"]];
  for (const i of cart.items) {
    rows.push([
      i.product_name,
      i.product_unit,
      qty(i.quantity),
      plain(i.price_paid),
      plain(i.line_total),
      i.checked ? "yes" : "no",
    ]);
  }
  rows.push(["Total", "", "", "", plain(cart.total), ""]);
  return rows.map((r) => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
}

export const cartFilename = (ext, date = new Date()) =>
  `shopping-list-${date.toISOString().slice(0, 10)}.${ext}`;

// hands the file to the browser as a download
export function downloadFile(filename, content, mime) {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
