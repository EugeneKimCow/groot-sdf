CREATE SCHEMA IF NOT EXISTS groot_demo;

CREATE TABLE IF NOT EXISTS groot_demo.dataset (
  dataset_id text PRIMARY KEY,
  classification text NOT NULL CHECK (classification = 'synthetic'),
  logical_as_of timestamptz NOT NULL,
  manifest_sha256 char(64) NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$')
);

CREATE TABLE IF NOT EXISTS groot_demo.plan_version (
  dataset_id text NOT NULL REFERENCES groot_demo.dataset(dataset_id) ON DELETE CASCADE,
  plan_id text NOT NULL,
  version_code text NOT NULL,
  parent_plan_id text,
  status text NOT NULL,
  assumptions jsonb NOT NULL,
  PRIMARY KEY (dataset_id, plan_id),
  FOREIGN KEY (dataset_id, parent_plan_id)
    REFERENCES groot_demo.plan_version(dataset_id, plan_id)
    DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE IF NOT EXISTS groot_demo.planning_case (
  dataset_id text NOT NULL REFERENCES groot_demo.dataset(dataset_id) ON DELETE CASCADE,
  scenario_id text NOT NULL,
  case_label text NOT NULL,
  review_status text NOT NULL CHECK (review_status IN ('reviewed', 'unreviewed')),
  reviewed_assessment_ref text,
  plan_id text NOT NULL,
  supplier_id text NOT NULL,
  material_id text NOT NULL,
  product_id text NOT NULL,
  plant_id text NOT NULL,
  customer_id text NOT NULL,
  period_id text NOT NULL,
  committed_quantity integer NOT NULL CHECK (committed_quantity >= 0),
  available_material_quantity integer NOT NULL CHECK (available_material_quantity >= 0),
  capacity_quantity integer NOT NULL CHECK (capacity_quantity >= 0),
  production_quantity integer NOT NULL CHECK (production_quantity >= 0),
  shipment_quantity integer NOT NULL CHECK (shipment_quantity >= 0),
  gap_quantity integer NOT NULL CHECK (gap_quantity >= 0),
  unit text NOT NULL,
  PRIMARY KEY (dataset_id, scenario_id),
  FOREIGN KEY (dataset_id, plan_id)
    REFERENCES groot_demo.plan_version(dataset_id, plan_id),
  CHECK (production_quantity <= available_material_quantity),
  CHECK (production_quantity <= capacity_quantity),
  CHECK (shipment_quantity <= production_quantity),
  CHECK (gap_quantity = committed_quantity - shipment_quantity),
  CHECK ((review_status = 'reviewed') = (reviewed_assessment_ref IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS groot_demo.engineering_case (
  dataset_id text NOT NULL REFERENCES groot_demo.dataset(dataset_id) ON DELETE CASCADE,
  change_id text NOT NULL,
  target_design_id text NOT NULL,
  material_id text NOT NULL,
  review_status text NOT NULL CHECK (review_status IN ('reviewed', 'unreviewed')),
  risk_classification text NOT NULL,
  causal_conclusion boolean NOT NULL DEFAULT false,
  decision_status text NOT NULL,
  reviewed_assessment_ref text,
  PRIMARY KEY (dataset_id, change_id),
  CHECK (causal_conclusion = false),
  CHECK ((review_status = 'reviewed') = (reviewed_assessment_ref IS NOT NULL))
);
