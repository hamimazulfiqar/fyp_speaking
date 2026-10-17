# Local no-login demo mode

This development-only mode lets the Speaking mock-test flow run without login or the gateway.

Turn it on by setting `SPEAKING_DEV_AUTH_BYPASS=true` in `speaking/.env` and `VITE_SPEAKING_API_URL=http://localhost:8002` in `fyp_frontend/.env`, then restart both servers.

Turn it off by removing either flag or setting it to `false`, then restart both servers.

The service refuses to start when the switch is on and `DEBUG` is false.

Never enable this switch in a deployment.

Run `python manage.py clear_dev_sessions` to remove the test data created by this mode.
