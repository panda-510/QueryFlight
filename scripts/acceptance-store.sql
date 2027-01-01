-- Only for a new disposable Compose database-demo fixture. Never reset a source.
\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
  IF current_database() <> 'queryflight_external' OR current_user <> 'external_owner'
  THEN RAISE EXCEPTION 'Expected the disposable QueryFlight fixture'; END IF;
END $$;
CREATE TABLE public.customers(
  id serial PRIMARY KEY, name varchar(100), email varchar(150), city varchar(100),
  created_at timestamp without time zone DEFAULT now()
);
CREATE TABLE public.products(
  id serial PRIMARY KEY, name varchar(150), category varchar(100), price numeric(10,2), stock integer
);
CREATE TABLE public.orders(
  id serial PRIMARY KEY, customer_id integer REFERENCES public.customers,
  product_id integer REFERENCES public.products, amount numeric(10,2),
  status varchar(30), created_at timestamp without time zone
);
INSERT INTO public.customers(created_at)
  SELECT timestamp '2025-01-01' FROM generate_series(1,100000);
INSERT INTO public.products(name) SELECT 'product-'||i FROM generate_series(1,10000) i;
INSERT INTO public.orders(customer_id,product_id,amount,created_at)
  SELECT 1+(i%100000),1+(i%10000),i%500,timestamp '2025-01-01' FROM generate_series(1,1000000) i;
CREATE INDEX idx_orders_status ON public.orders(status);
CREATE INDEX idx_orders_status_duplicate ON public.orders(status);
GRANT SELECT ON public.orders, public.products, public.customers TO queryflight_reader;
ANALYZE public.orders;
ANALYZE public.customers;
ANALYZE public.products;
COMMIT;
