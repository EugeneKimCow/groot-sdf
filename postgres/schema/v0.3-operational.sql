CREATE SCHEMA IF NOT EXISTS groot_ops;

CREATE TABLE IF NOT EXISTS groot_ops.scenario_snapshot (
    scenario_id text PRIMARY KEY,
    classification text NOT NULL CHECK (classification = 'synthetic'),
    logical_as_of timestamptz NOT NULL,
    manifest_sha256 char(64) NOT NULL,
    snapshot_fingerprint char(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS groot_ops.customer_commitment (
    scenario_id text PRIMARY KEY REFERENCES groot_ops.scenario_snapshot(scenario_id) ON DELETE CASCADE,
    deviation_id text NOT NULL,
    plan_id text NOT NULL,
    customer_id text NOT NULL,
    product_id text NOT NULL,
    period_id text NOT NULL,
    due_date date NOT NULL,
    committed_quantity integer NOT NULL CHECK (committed_quantity >= 0),
    unit text NOT NULL
);

CREATE TABLE IF NOT EXISTS groot_ops.material_supply (
    scenario_id text PRIMARY KEY REFERENCES groot_ops.scenario_snapshot(scenario_id) ON DELETE CASCADE,
    material_id text NOT NULL,
    supplier_id text NOT NULL,
    planned_receipt_date date NOT NULL,
    delayed_receipt_date date NOT NULL,
    production_cutoff_date date NOT NULL,
    initial_inventory_quantity integer NOT NULL CHECK (initial_inventory_quantity >= 0),
    planned_receipt_quantity integer NOT NULL CHECK (planned_receipt_quantity >= 0),
    available_by_cutoff_quantity integer NOT NULL CHECK (available_by_cutoff_quantity >= 0),
    delayed_quantity integer NOT NULL CHECK (delayed_quantity >= 0),
    unit text NOT NULL
);

CREATE TABLE IF NOT EXISTS groot_ops.production_outcome (
    scenario_id text PRIMARY KEY REFERENCES groot_ops.scenario_snapshot(scenario_id) ON DELETE CASCADE,
    plant_id text NOT NULL,
    capacity_quantity integer NOT NULL CHECK (capacity_quantity >= 0),
    material_usage_per_unit numeric NOT NULL CHECK (material_usage_per_unit > 0),
    production_quantity integer NOT NULL CHECK (production_quantity >= 0),
    shipment_quantity integer NOT NULL CHECK (shipment_quantity >= 0),
    gap_quantity integer NOT NULL CHECK (gap_quantity >= 0)
);
