"""Historical endpoint probe; run explicitly, never during pytest collection."""

if __name__ == "__main__":
    import requests

    with open("tests/image.jpg", "rb") as image:
        response = requests.post(
            "http://localhost:8000/uploadimage/",
            files={"image": image},
            timeout=30,
        )
    response.raise_for_status()
    print(response.json())
