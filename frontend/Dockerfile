FROM node:20-alpine

WORKDIR /app

# Copy just the two lockfile-related files first so Docker's layer cache
# only re-runs `npm ci` when dependencies actually change, not on every
# source edit — same reasoning as backend/Dockerfile's requirements.txt
# copy-then-install split.
COPY package.json package-lock.json ./
RUN npm ci

# Redundant with docker-compose.yml's bind mount in dev (./frontend:/app
# overrides this at runtime), but makes the image self-contained — useful
# for CI or a future prod build that doesn't bind-mount source.
COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev"]
