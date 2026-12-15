import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'com.ridesync.app',
  appName: 'RideSync',
  webDir: 'dist',
  server: {
    // Serve the bundled web app from http://localhost so it can reach the plain-HTTP
    // development API. Switch to 'https' once the API is deployed behind TLS.
    androidScheme: 'http',
  },
}

export default config
