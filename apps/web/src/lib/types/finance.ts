/**
 * Mortgage, total-cost-of-ownership and rent-vs-buy types.
 *
 * Part of the `@/lib/types` package.
 */

export interface MortgageInput {
  property_price: number;
  down_payment_percent?: number;
  interest_rate?: number;
  loan_years?: number;
}

export interface MortgageResult {
  monthly_payment: number;
  total_interest: number;
  total_cost: number;
  down_payment: number;
  loan_amount: number;
  breakdown: Record<string, number>;
}

export interface TCOInput {
  property_price: number;
  down_payment_percent?: number;
  interest_rate?: number;
  loan_years?: number;
  monthly_hoa?: number;
  annual_property_tax?: number;
  annual_insurance?: number;
  monthly_utilities?: number;
  monthly_internet?: number;
  monthly_parking?: number;
  maintenance_percent?: number;
}

export interface TCOResult {
  // Mortgage components
  monthly_payment: number;
  total_interest: number;
  down_payment: number;
  loan_amount: number;
  // TCO components (monthly)
  monthly_mortgage: number;
  monthly_property_tax: number;
  monthly_insurance: number;
  monthly_hoa: number;
  monthly_utilities: number;
  monthly_internet: number;
  monthly_parking: number;
  monthly_maintenance: number;
  monthly_tco: number;
  // TCO components (annual)
  annual_mortgage: number;
  annual_property_tax: number;
  annual_insurance: number;
  annual_hoa: number;
  annual_utilities: number;
  annual_internet: number;
  annual_parking: number;
  annual_maintenance: number;
  annual_tco: number;
  // Total over loan term
  total_ownership_cost: number;
  total_all_costs: number;
  breakdown: Record<string, number>;
}

// Task #52: Enhanced TCO types
export interface TCOProjection {
  year: number;
  cumulative_cost: number;
  cumulative_principal_paid: number;
  cumulative_interest_paid: number;
  cumulative_equity: number;
  property_value_estimate: number;
  loan_balance: number;
  annual_cost: number;
}

export interface EnhancedTCOResult extends TCOResult {
  projections: TCOProjection[];
  percentage_breakdown: Record<string, number>;
  fixed_costs_monthly: number;
  variable_costs_monthly: number;
  discretionary_costs_monthly: number;
}

export interface TCOLocationDefaults {
  country: string;
  region: string;
  property_tax_rate: number;
  avg_insurance_rate: number;
  avg_utilities_per_sqm: number;
  avg_internet: number;
  avg_parking: number;
  currency: string;
}

export interface TCOComparisonInput {
  scenario_a: TCOInput;
  scenario_b: TCOInput;
  scenario_a_name?: string;
  scenario_b_name?: string;
  comparison_years?: number;
  appreciation_rate?: number;
  priority_monthly_cashflow?: number;
  priority_long_term_equity?: number;
  priority_total_cost?: number;
}

export interface TCOComparisonResult {
  scenario_a: EnhancedTCOResult;
  scenario_b: EnhancedTCOResult;
  scenario_a_name: string;
  scenario_b_name: string;
  monthly_cost_difference: number;
  total_cost_difference: number;
  equity_difference: number;
  break_even_years: number | null;
  a_advantages: string[];
  b_advantages: string[];
  recommendation: string;
  recommendation_reason: string;
  priority_score_a: number;
  priority_score_b: number;
}

// Task #42: Rent vs Buy Calculator
export interface RentVsBuyInput {
  property_price: number;
  monthly_rent: number;
  down_payment_percent?: number;
  interest_rate?: number;
  loan_years?: number;
  annual_property_tax?: number;
  annual_insurance?: number;
  monthly_hoa?: number;
  maintenance_percent?: number;
  appreciation_rate?: number;
  rent_increase_rate?: number;
  investment_return_rate?: number;
  marginal_tax_rate?: number;
  projection_years?: number;
}

export interface YearlyBreakdown {
  year: number;
  annual_rent: number;
  cumulative_rent: number;
  invested_savings_value: number;
  annual_mortgage: number;
  annual_property_tax: number;
  annual_insurance: number;
  annual_maintenance: number;
  annual_hoa: number;
  annual_total_ownership_cost: number;
  cumulative_ownership_cost: number;
  property_value: number;
  loan_balance: number;
  equity: number;
  tax_savings: number;
  net_ownership_cost: number;
  net_benefit: number;
}

export interface RentVsBuyResult {
  monthly_mortgage: number;
  monthly_rent_initial: number;
  break_even_years: number | null;
  recommendation: string;
  total_rent_paid: number;
  total_ownership_cost: number;
  total_equity_built: number;
  final_property_value: number;
  opportunity_cost_of_buying: number;
  net_buying_advantage: number;
  yearly_breakdown: YearlyBreakdown[];
}
