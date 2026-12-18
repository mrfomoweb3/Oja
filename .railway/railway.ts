// Ọjà on Railway (replaces fly.toml). Preview: `railway config plan`; apply: `railway config apply`.
// One Docker image, two services: `api` (webhook, boards, profiles) and `worker` (timers + nightly
// retention purge), chosen by OJA_PROCESS in start.sh. Variables (secrets included) are NOT managed
// here: set them with `railway variable set` (see docs/DEPLOY.md).
// Everything runs in Amsterdam: the nearest Railway region to Nigeria, and next to Telegram's Bot API.
import { bucket, defineRailway, postgres, project, redis, service } from "railway/iac";

const REGION = "europe-west4-drams3a";

const dockerBuild = {
  builder: "DOCKERFILE",
  dockerfilePath: "Dockerfile",
  watchPatterns: ["oja/**", "pyproject.toml", "uv.lock", "Dockerfile", "start.sh", "alembic.ini"],
} as const;

export default defineRailway(() => {
  const Redis = redis("Redis", {
    region: REGION,
    volume: { alerts: { usage: { "100": {}, "80": {}, "95": {} } }, allowOnlineResize: true, region: REGION, sizeMB: 5000 },
  });
  Redis.deploy = {
    multiRegionConfig: { [REGION]: { numReplicas: 1 } },
    startCommand:
      '/bin/sh -c "rm -rf $RAILWAY_VOLUME_MOUNT_PATH/lost+found/ && exec docker-entrypoint.sh redis-server --requirepass $REDIS_PASSWORD --save 60 1 --dir $RAILWAY_VOLUME_MOUNT_PATH"',
  };
  Redis.networking = { privateNetworkEndpoint: "redis" };

  const Postgres = postgres("Postgres", {
    region: REGION,
    volume: { alerts: { usage: { "100": {}, "80": {}, "95": {} } }, allowOnlineResize: true, region: REGION, sizeMB: 5000 },
  });
  Postgres.deploy = { multiRegionConfig: { [REGION]: { numReplicas: 1 } } };
  Postgres.networking = { privateNetworkEndpoint: "postgres" };

  // voice notes and Deal Sheets (private; S3_* variables on both services)
  const ojaPrivate = bucket("oja-private", { region: "ams" });

  const api = service("api", { build: dockerBuild, replicas: { [REGION]: 1 } });
  api.deploy = {
    healthcheckPath: "/health/ready", // migrations run before uvicorn starts (start.sh)
    healthcheckTimeout: 120,
    restartPolicyType: "ON_FAILURE",
    restartPolicyMaxRetries: 10,
  };

  const worker = service("worker", { build: dockerBuild, replicas: { [REGION]: 1 } });
  worker.deploy = { restartPolicyType: "ALWAYS" };

  // the Next.js site (landing, Live Board, sign-in, profile, admin): apps/web/Dockerfile,
  // deployed with `railway up apps/web --path-as-root --service web`
  const web = service("web", {
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile", watchPatterns: ["app/**", "components/**", "lib/**", "public/**", "package.json", "pnpm-lock.yaml", "next.config.ts", "Dockerfile"] },
    replicas: { [REGION]: 1 },
  });
  web.deploy = { restartPolicyType: "ON_FAILURE", restartPolicyMaxRetries: 10 };

  return project("oja", {
    variables: { managed: false },
    resources: [Redis, Postgres, ojaPrivate, api, worker, web],
  });
});
