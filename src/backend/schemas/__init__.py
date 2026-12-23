# Request and response models (Pydantic v2), one module per router. Routes declare them
# as body types and `response_model`, so Swagger documents both sides and FastAPI checks
# every response before it is sent.
