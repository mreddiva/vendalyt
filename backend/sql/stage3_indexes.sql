CREATE INDEX IF NOT EXISTS idx_items_category_id ON items USING btree (category_id);
CREATE INDEX IF NOT EXISTS idx_sales_sale_date ON sales USING btree (sale_date);
CREATE INDEX IF NOT EXISTS idx_sales_platform_date ON sales USING btree (platform_id, sale_date);
