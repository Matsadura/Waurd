# Production build of the SvelteKit app. The repo uses adapter-auto, which
# has no Node target, so the build swaps in adapter-node.
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
# SvelteKit checks its env variables while building, too
ARG BACKEND_URL
ARG PUBLIC_BACKEND_URL
ENV BACKEND_URL=$BACKEND_URL PUBLIC_BACKEND_URL=$PUBLIC_BACKEND_URL
RUN npm install --no-save @sveltejs/adapter-node \
    && sed -i 's#@sveltejs/adapter-auto#@sveltejs/adapter-node#' vite.config.ts \
    && npm run build \
    && npm prune --omit=dev

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/build ./build
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/package.json ./
USER node
EXPOSE 3000
CMD ["node", "build"]
