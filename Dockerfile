# Docker official image, mirrored on ECR Public (no Docker Hub rate limit)
FROM public.ecr.aws/docker/library/nginx:alpine
COPY index.html /usr/share/nginx/html/index.html