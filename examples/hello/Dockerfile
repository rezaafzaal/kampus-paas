FROM node:24-alpine
WORKDIR /app
COPY package.json server.js ./
ARG VERSI=1
ENV VERSI=$VERSI
EXPOSE 3000
USER node
CMD ["node", "server.js"]
