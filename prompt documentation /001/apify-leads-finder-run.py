from apify_client import ApifyClient

client = ApifyClient("<YOUR_API_TOKEN>")

run_input = { "email_status": ["validated"] }

run = client.actor("code_crafter/leads-finder").call(run_input=run_input)

for item in client.dataset(run.default_dataset_id).iterate_items():
    print(item)
