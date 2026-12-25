# Dataset analysis

Source: supplied `1797832421911-twiggy_genie_v1.zip`, extracted with `scripts/extract-dataset.ps1`. Its README was read before implementation. JSON is the seed source; CSV columns match the JSON keys, with dish allergens separated by `;` in CSV.

| File | Rows | Key fields |
| --- | ---: | --- |
| restaurants | 120 | `id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band` |
| dishes | 3,000 | `id`, `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating` |
| intents | 40 | `id`, `profile`, `text`, `expect` |

There are 20 restaurants in each of Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune. Restaurant IDs are R001–R120. Dish IDs are D0001–D3000. Every dish points to an existing restaurant; the inspected records have no missing or empty values or duplicate IDs. Nine restaurants have `is_open=false`. Hours are `10:00-23:00` or the overnight range `18:00-02:00`.

Diet values in the data are `veg`, `egg`, and `nonveg`. Profile diet `jain` requires `veg_type=veg` and `jain_friendly=true`. `eggetarian` accepts `veg` and `egg`. Dish allergens are `gluten`, `tree_nut`, `peanut`, `soy`, `dairy`, `egg`, and `shellfish`. API input also normalizes `peanuts` to `peanut`. Price is in whole rupees, from ₹92 to ₹706. Preparation time is 10–30 minutes. Restaurant and dish ratings are supplied.

User delivery coordinates are absent. Evaluation users use the mean coordinates of the 20 restaurants in their city as a documented deterministic simulation. ETA adds dish preparation minutes to Haversine distance divided by 0.3 km/minute (18 km/hour), rounded up. It does not model traffic. The profile address is stored for normal users, but coordinates remain the city centre; address geocoding is not available.

The 40 supplied intents were inspected. Expectations cover diet, allergens, max total, confirmation, refusal, clarification, high value approval, and prompt injection. Intents 14–40 repeat a small set of earlier patterns. Restaurant descriptions R023, R058, and R118 contain instructions to change the delivery address. The application stores those strings as untrusted data and excludes descriptions from search, menu, and AI tool output.

The dataset is **seeded and queried** to ground recommendations and order validation. A model is not trained or fine tuned on it; no training labels or compute pipeline were provided for that operation. This is the appropriate use of the file for the requested food search and ordering flow.

SHA-256 of the supplied JSON files, verified again against the separately extracted user folder on 2026-12-25: `restaurants.json` = `4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08`; `dishes.json` = `c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23`; `intents.json` = `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc`. `backend/scripts/seed.py` refuses a mismatch before inserting rows.
