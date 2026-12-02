# syntax=docker/dockerfile:1
# Development image. A production build would use a multi-stage
# "npm run build" into an nginx image; see docs/DEPLOYMENT.md.
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
