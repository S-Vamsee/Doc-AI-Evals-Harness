# Approved keyed-field definitions

Owner approved this version on 2026-11-16; the 7 held-back-set documents below (44 fields) were added and owner-approved on 2026-12-06, subject to the two corrections recorded inline. This is the single source for the shared extraction rules and keyed-field definitions.

## Shared rules for every field

1. Return null when the field value is not printed.
2. Never derive a field value from another value or from an identifier.
3. Copy identifiers and currency markers exactly as printed; add none.
4. Return dates as printed.
5. Leave out specimen or sample markings.

## `contract_amendment_001`

- `amendment_reference` — The amendment's own reference identifier; excludes identifiers for other agreements or work orders.
- `effective_date` — The date the amendment takes effect; excludes the signing date.
- `old_expense_cap` — The expense cap before the amendment; excludes the replacement cap.
- `new_expense_cap` — The replacement expense cap; excludes the previous cap.
- `acceptance_window_days` — The revised endpoint of the acceptance window in business days; excludes the former endpoint.

## `contract_offer_001`

- `employer_name` — The organization making the offer; excludes the candidate and staff titles.
- `candidate_name_with_id` — The candidate name together with its attached candidate identifier; excludes the employer.
- `start_date` — The proposed employment start date; excludes the offer-expiry date.
- `hourly_rate` — The pay rate per hour; excludes annual or monthly pay.
- `offer_expiry_date` — The date the offer expires; excludes the employment start date.

## `filing_001`

- `company_name` — The filing company's legal name; excludes companies mentioned as customers or partners.
- `fiscal_year_end_date` — The fiscal year-end date; excludes filing and publication dates.
- `gross_profit_2024_thousands` — Gross profit in the target fiscal-year column at the table's stated scale; excludes sales and net income.
- `net_income_2024_thousands` — Net income in the target fiscal-year column at the table's stated scale; excludes gross profit and sales.

## `form_001`

- `applicant_name` — The person applying; excludes that person's role and organization.
- `applicant_role` — The applicant's job title or role; excludes their name and organization.
- `applicant_organization` — The organization represented by the applicant; excludes the person's name and title.
- `project_name` — The proposed project's title; excludes its category.
- `project_type` — The project's stated category; excludes its title and unselected form choices.
- `application_due_date` — The submission deadline; excludes the form-preparation date.

## `form_handwritten_001`

- `patient_name` — The patient named on the form; excludes the signer if different.
- `form_date` — The date of the patient form; excludes unrelated dates.
- `symptoms` — The patient's symptom description; excludes instructions and form annotations.
- `instruction` — The care instruction on the form; excludes symptoms and form descriptors.
- `signature` — The signer's written mark or name in the signature field; excludes printed form labels.

## `form_library_001`

- `organization_name` — The library named on the form; excludes an applicant's name.
- `form_title` — The title of the form; excludes section headings.
- `membership_types` — The membership categories offered, including their eligibility qualifiers; excludes an applicant's selection.
- `interests_list` — The interest categories offered as choices; excludes an applicant's selected interests.
- `full_name` — The applicant's full name in the full-name field; excludes names printed elsewhere on the form.

## `invoice_001`

- `invoice_number` — This invoice's identifier; excludes order and account identifiers.
- `invoice_date` — The issue date of this invoice; excludes its due date.
- `due_date` — The payment-due date; excludes the invoice issue date.
- `vendor_name` — The organization issuing the invoice; excludes the billed customer.
- `total_amount` — The final invoice total due; excludes subtotals and line amounts.

## `invoice_002`

- `invoice_number` — This invoice's identifier; excludes order and account identifiers.
- `vendor_name` — The seller or issuer; excludes the billed customer.
- `customer_name` — The buyer or billed organization; excludes the seller.
- `total_amount` — The final invoice total; excludes item amounts and subtotals.
- `due_date` — The payment-due date; excludes the invoice issue date.

## `invoice_003`

- `supplier_name_with_id` — The supplier's name together with its attached supplier identifier; excludes the buyer.
- `buyer_name` — The buying organization's name alone; excludes its attached buyer identifier and the supplier.
- `invoice_date` — The date this invoice was issued; excludes its due date.
- `due_date` — The payment-due date for this invoice; excludes its issue date.
- `total_amount` — The final invoice amount; excludes line amounts and subtotals.

## `notice_001`

- `notice_date` — The date the notice was issued; excludes interruption dates.
- `first_affected_area` — The first named area affected by the interruption; excludes later affected areas.
- `interruption_date` — The interruption date for the first affected area; excludes the notice date and other areas' dates.
- `start_time` — The start of the first affected area's interruption; excludes other areas' times.
- `end_time` — The end of the first affected area's interruption; excludes other areas' times.
- `issuer_name` — The organization issuing the notice; excludes the signer's job title.

## `receipt_001`

- `merchant_name` — The seller named on the receipt; excludes the customer and payment provider.
- `purchase_date` — The date of the purchase; excludes a later settlement date.
- `total_amount` — The final receipt total; excludes individual item amounts.
- `payment_method` — The tender method used for the purchase; excludes payment-account details.

## `receipt_002`

- `merchant_name` — The seller named on the receipt; excludes the customer.
- `order_number` — This purchase's order identifier; excludes receipt and account identifiers.
- `purchase_date` — The purchase date; excludes a settlement date.
- `total_amount` — The final receipt total; excludes individual item amounts.
- `customer_name` — A customer named for this purchase; excludes the merchant and payment provider.

## `scan_agreement_001`

- `licensor_name` — The person identified as licensor; excludes the licensee and witnesses.
- `licensor_address` — The licensor's address; excludes the licensed premises and licensee's address.
- `agreement_date` — The date the agreement was executed; excludes the licence start date.
- `monthly_licence_fee` — The recurring licence fee per month; excludes deposits and one-time charges.

## `scan_invoice_001`

- `invoice_number` — This invoice's identifier; excludes order and account identifiers.
- `invoice_date` — The issue date of this invoice; excludes its due date.
- `due_date` — The payment-due date; excludes the invoice issue date.
- `total_amount` — The final amount due on the invoice; excludes line amounts and subtotals.
- `vendor_name` — The organization issuing the invoice; excludes the billed party.

## `scan_letter_001`

- `issuer_name` — The organization sending the letter; excludes its recipient.
- `letter_date` — The date of the letter; excludes the charge's effective date.
- `reference_number` — This letter's reference identifier; excludes account identifiers.
- `new_monthly_charge` — The revised recurring monthly charge; excludes the previous charge.
- `effective_date` — The date the revised charge begins; excludes the letter date.

## `scan_notice_001`

- `notice_date` — The date the notice was issued; excludes scheduled water-off dates.
- `block_a_water_off_date` — The date of Block A's water-off event; excludes dates for other blocks.
- `block_a_water_off_start` — The start time of Block A's water-off interval; excludes other blocks' times.
- `block_a_water_off_end` — The end time of Block A's water-off interval; excludes other blocks' times.
- `signer_name` — The person signing the notice; excludes the issuing association and titles.

## `scan_report_001`

- `organization_name` — The organization issuing the report; excludes referenced partners.
- `report_period` — The period covered by the report; excludes its publication date.
- `days_open` — The number of days open during the report period; excludes visits and loans.
- `annual_visits` — The total visits reported for the period; excludes loans and other activity counts.
- `printed_book_loans` — The printed-book loan count for the period; excludes digital loans and visits.

## `statement_001`

- `bank_name` — The institution issuing the statement; excludes the account holder.
- `account_holder` — The named owner of the account; excludes the issuing bank.
- `account_number` — This statement's account identifier; excludes routing and transaction identifiers.
- `period_start_date` — The opening date of the statement period; excludes transaction dates.
- `opening_balance` — The balance at the beginning of the period; excludes transactions and closing balance.
- `closing_balance` — The balance at the end of the period; excludes transactions and opening balance.
- `routing_number` — A routing identifier for this bank account; excludes the account number.

## `utility_001`

- `provider_name` — The utility provider issuing the bill; excludes the account holder.
- `account_number` — This utility account's identifier; excludes meter and bill identifiers.
- `billing_period_start` — The first date of the billed service period; excludes the bill date.
- `billing_period_end` — The last date of the billed service period; excludes payment dates.
- `total_due` — The final amount payable on the bill; excludes usage figures and line charges.
- `meter_serial_number` — The physical meter's serial identifier; excludes the utility account number.

## `w2_001`

- `employer_name` — The employer's legal name; excludes the employee and payroll provider.
- `employee_name` — The employee's complete name; excludes the employer and other people.
- `tax_year` — The tax year stated for the form; excludes other dates and years.
- `social_security_wages` — The amount in the Social Security wages box; excludes other wage and tax boxes.
- `wages` — The amount in the general wages box; excludes Social Security and Medicare wage boxes.
- `federal_income_tax_withheld` — The amount in the federal income-tax-withheld box; excludes other withholding boxes.

## Held-back set (owner-approved 2026-12-06)

These 7 documents' 44 fields were drafted from each field's identifier, stated
type, and general domain knowledge of the document kind -- never from the
held-back ground truth's own values -- then reviewed and approved by the owner,
including two semantic corrections to the two W-9 documents' `ein` and
`entity_name` definitions. See
`Claude/plan/PROPOSED_HELDBACK_FIELD_DEFINITIONS.md` for the full review record
(reuse classification, the three ambiguity resolutions, and the fiscal-year/
currency/unit-normalization check).

## `certificate_of_insurance_princeton`

- `certificate_holder_name` — The party to whom the certificate is issued, as printed in the certificate holder block.
- `insured_name` — The name of the insured party, as printed in the policy information section.
- `producer_name` — The name of the insurance producer or broker who issued the certificate.
- `policy_number_general_liability` — The policy number for the certificate's general liability coverage line.
- `certificate_number` — The certificate's own identifying number; excludes any policy number.
- `certificate_date` — The date the certificate itself was issued.
- `general_aggregate_limit` — The stated general aggregate limit for general liability coverage.
- `each_occurrence_limit` — The stated each-occurrence limit for general liability coverage.

## `lta_bill_of_lading`

- `shipper_name` — The shipper named on the bill of lading.
- `consignee_name` — The consignee named on the bill of lading.
- `bill_of_lading_number` — The bill of lading's own reference number.
- `port_of_loading` — The port where the shipment was loaded aboard the vessel.
- `port_of_discharge` — The designated port where cargo is unloaded from the carrying vessel, distinguished from the final place of delivery.
- `shipment_date` — The date the shipment was placed on board the vessel (the "shipped on board" date), as distinct from the bill of lading's place/date of issue.

## `maryland_property_assessment`

- `owner_name` — The property owner named on the assessment notice.
- `property_address` — The address of the assessed property.
- `notice_number` — The assessment notice's own identifying number.
- `notice_date` — The date the notice was issued.
- `prior_market_value` — The property's market value before this reassessment.
- `current_market_value` — The property's new total market value as assessed.
- `current_land_value` — The land component of the current market value.
- `current_improvements_value` — The improvements component of the current market value.
- `market_value_change` — The stated change in market value between the prior and current assessment.
- `parcel_number` — The property parcel identifier assigned by the relevant authority, distinguished from account numbers and addresses.

## `pdf_solutions_10k`

- `state_of_incorporation` — The state or jurisdiction under which the filer is incorporated, as stated on the filing's cover page.
- `ein` — The filer's Employer Identification Number, as stated on the filing's cover page.
- `address` — The filer's principal executive offices address, as stated on the filing's cover page.
- `revenue_2024` — Total revenue for fiscal year 2024 as reported in the filing; excludes revenue for other fiscal years.
- `revenue_2023` — Total revenue for fiscal year 2023 as reported in the filing; excludes revenue for other fiscal years.
- `gross_profit_2024` — Gross profit for fiscal year 2024 as reported in the filing; excludes revenue and net income.

## `vcu_health_itemized_bill`

- `total_charges` — The total amount charged for the services billed.
- `insurance_payments_and_adjustments` — The total of insurance payments and adjustments applied to the charges.
- `patient_payments_and_adjustments` — The total of patient payments and adjustments applied to the charges.
- `total_balance` — The remaining balance after insurance and patient payments and adjustments.
- `facility_name` — The name of the billing facility or provider.
- `first_service_date` — The date of the first service listed on the bill.

## `w9_att_dw_holdings`

- `entity_name` — The taxpayer's legal name in the primary name field of Form W-9.
- `ein` — The Employer Identification Number stated on Form W-9.
- `address` — The entity's address as stated on the form.
- `federal_tax_classification` — The federal tax classification checked or stated on the form (e.g. individual, corporation, partnership, LLC).

## `w9_att_world_personnel`

- `entity_name` — The taxpayer's legal name in the primary name field of Form W-9.
- `ein` — The Employer Identification Number stated on Form W-9.
- `address` — The entity's address as stated on the form.
- `federal_tax_classification` — The federal tax classification checked or stated on the form (e.g. individual, corporation, partnership, LLC).
