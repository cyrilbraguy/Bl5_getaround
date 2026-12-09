docker build -t api_getaround_predict .
docker run --env-file .env -p 8000:8000 api_getaround_predict

# ou 
docker-compose up --build