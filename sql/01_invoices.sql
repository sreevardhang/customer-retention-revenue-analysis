PRAGMA foreign_keys = ON;
CREATE TABLE invoices(
  customer TEXT NOT NULL, invoice INTEGER PRIMARY KEY, day TEXT NOT NULL,
  market TEXT NOT NULL CHECK(market IN ('UK','International')),
  gross_pence INTEGER NOT NULL CHECK(gross_pence>=0),
  credits_pence INTEGER NOT NULL CHECK(credits_pence>=0),
  lines INTEGER NOT NULL CHECK(lines>0),
  CHECK(gross_pence + credits_pence > 0)
) STRICT;
CREATE INDEX buyer_date ON invoices(customer,day);
CREATE INDEX activity ON invoices(day,customer);
CREATE TABLE cutoffs(as_of TEXT PRIMARY KEY);

