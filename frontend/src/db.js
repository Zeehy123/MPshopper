import Dexie from "dexie";

export const db = new Dexie("grocery-shopper");

db.version(1).stores({
  categories: "id, name, serverId",
  stores: "id, name, serverId",
  products: "id, name, categoryId, serverId",
  priceHistory: "id, productId, recordedAt, serverId",
  trips: "id, date, serverId",
  tripItems: "id, tripId, productId, serverId",
  outbox: "++seq, table, recordId",
  meta: "key",
});

// version 2: barcodes on products, and the pantry (what is at home)
db.version(2).stores({
  products: "id, name, categoryId, serverId, barcode",
  pantry: "id, productId, serverId",
});

export const newId = () => crypto.randomUUID();

// timestamps that always increase, so records created together keep their order
let last = 0;
export function now() {
  last = Math.max(Date.now(), last + 1);
  return new Date(last).toISOString();
}

// run several writes together: all succeed or none do
export const tx = (fn) => db.transaction("rw", db.tables, fn);

// write a record and note the change for the sync step (use inside tx)
export async function save(table, record) {
  record.updatedAt = now();
  await db[table].put(record);
  await db.outbox.add({
    table,
    op: "upsert",
    recordId: record.id,
    serverId: record.serverId ?? null,
    at: record.updatedAt,
  });
  return record;
}

export async function remove(table, record) {
  await db[table].delete(record.id);
  await db.outbox.add({
    table,
    op: "delete",
    recordId: record.id,
    serverId: record.serverId ?? null,
    at: now(),
  });
}

// Empties this device's copy of the data (used when the account switches to, or away
// from, a household's shared data). The signed-in user is remembered.
export async function resetLocalData() {
  const userId = (await db.meta.get("userId"))?.value;
  await db.transaction("rw", db.tables, async () => {
    await Promise.all(db.tables.map((t) => t.clear()));
    if (userId !== undefined) await db.meta.put({ key: "userId", value: userId });
  });
}
