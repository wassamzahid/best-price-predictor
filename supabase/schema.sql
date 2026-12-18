-- Best Price Predictor - Supabase PostgreSQL Schema
-- Run this SQL inside your Supabase SQL Editor before enabling SUPABASE_URL and SUPABASE_KEY.

create extension if not exists "pgcrypto";

create table if not exists public.stores (
    id uuid primary key default gen_random_uuid(),
    slug text not null unique,
    name text not null,
    website_url text not null,
    created_at timestamptz not null default now()
);

create table if not exists public.products (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    brand text not null default 'Unknown',
    model text not null default 'Unknown',
    category text not null default 'General',
    specifications jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint products_name_model_unique unique (name, model)
);

create table if not exists public.price_history (
    id uuid primary key default gen_random_uuid(),
    product_id uuid not null references public.products(id) on delete cascade,
    store_id uuid not null references public.stores(id) on delete cascade,
    price numeric(12, 2) not null check (price >= 0),
    delivery_fee numeric(12, 2) not null default 0 check (delivery_fee >= 0),
    total_price numeric(12, 2) not null check (total_price >= 0),
    currency text not null default 'PKR',
    product_url text not null,
    is_demo boolean not null default true,
    recorded_at timestamptz not null default now()
);

create index if not exists idx_price_history_product_recorded
    on public.price_history (product_id, recorded_at desc);

create index if not exists idx_price_history_store
    on public.price_history (store_id);

-- Seed Pakistani online shopping platforms
insert into public.stores (slug, name, website_url) values
    ('daraz', 'Daraz.pk', 'https://www.daraz.pk'),
    ('priceoye', 'PriceOye.pk', 'https://priceoye.pk'),
    ('telemart', 'Telemart.pk', 'https://www.telemart.pk'),
    ('homeshopping', 'HomeShopping.pk', 'https://homeshopping.pk'),
    ('shophive', 'Shophive.com', 'https://www.shophive.com')
on conflict (slug) do update
set name = excluded.name,
    website_url = excluded.website_url;
