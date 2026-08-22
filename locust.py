from locust import HttpUser, task, between
import random

class RateLimiterTester(HttpUser):
    # This simulates a user waiting between 0.1 and 0.5 seconds between clicks.
    # Because our rate limiter allows 1 request/sec with a burst of 5,
    # this fast clicking will eventually trigger the rate limit!
    wait_time = between(0.1, 0.5)

    @task
    def access_data_endpoint(self):
        # We add a random query parameter just to ensure the browser/FastAPI 
        # doesn't cache the response.
        cache_buster = random.randint(1, 10000)
        
        # Make a GET request to the protected endpoint
        with self.client.get(f"/data?cb={cache_buster}", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 429:
                # We expect 429s! So we mark them as a success in Locust 
                # so they don't show up as unexpected "Failures" in the UI.
                # Instead, we will see the HTTP code breakdown.
                response.success()
            else:
                response.failure(f"Unexpected status code: {response.status_code}")