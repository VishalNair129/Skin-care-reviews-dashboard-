# Skin-care-reviews-dashboard

# Data files for the "Listing Audit" feature

These four files are the added data for one feature of a course assignment: PhD course 2581 "From Models to Agents: Agentic AI in Business I", WU Vienna, AI Feature Assignment (Stage 3). The notebook loads them from the raw links of this repository; they are not needed for anything else.

The feature compares what the listing of a skin care product promises (title, bullets, description, main picture) with what reviewers report, and shows quotes from both sides that code has checked.

## Files

| File | What it holds | Size |
|---|---|---|
| `listing_240.json` | For each of the 240 products of the course dataset (key: `parent_asin`): title, bullets, description, details, product type and the link of the main picture. Product metadata of the Amazon Reviews 2023 dataset. | 0.4 MB |
| `review_asin.json` | For each review of the course dataset (key: review id): the item (variant, `asin`) the customer bought. | 1.0 MB |
| `listing_findings.json` | One saved run of the model `claude-haiku-5-5` over the 8,099 reviews that report an unmet need in an area a listing also makes claims about. For each review: the group it was sorted into, the claim type, and the two quotes. The notebook re-checks every quote against the review and listing text when it loads, and drops any it cannot find. It is used only for the analytics panel and to pick which reviews a block shows; the model is also called live in the notebook. | 1.6 MB |
| `listing_images.json` | The main listing picture of each of the 240 products (key: `parent_asin`), resized to at most 512 pixels, as base64 JPEG. | 7.3 MB |

The code that made these files is in `prep_code.py`:

| File | What it holds |
|---|---|
| `prep_code.py` | the code that made the four files (not run by the notebook) |

## Source and use

The reviews, product texts and pictures come from the Amazon Reviews 2023 dataset (McAuley Lab, UC San Diego). Please see the dataset's own terms of use. The files are provided only so that the course notebook can be re-run for grading, and are not meant for any other use or for redistribution. They will be removed after the course.

## Limits

The sorting in `listing_findings.json` is by a language model, not by people. Listing texts and pictures may be newer than some reviews, and a product page describes one item while reviews may be about another variant of it. item while reviews may be about another variant of it.
 
