# Business Plans

Frappe Desk app for business planning, monthly forecasting, weekly cash management, budgets, reviews and Pitch Studio. Manual authoring, charts and exports work with AI disabled.

## Install

From a Bench on this machine, replace SITE with a development site name.

```sh
bench get-app file:///home/brianlinden/newLibraries/business_plans
bench --site SITE install-app business_plans
bench --site SITE migrate
```

For an existing installation, update the app checkout, install its new Python dependencies into the Bench environment, run the site migration and restart the workers. Test on a backup before upgrading production. The development checks used Frappe 17.0.0-dev.

Assign **Pitch Author** to authors. Open a saved **Business Plan** and choose **Pitch Studio**. Administrators can configure AI under **Business Plans → Settings → AI Configuration**. AI is off by default.

- [Planning Desk, forecasting and upgrade guide](docs/planning.md)
- [Pitch Studio guide and deployment contract](docs/pitch-studio.md)
- [Product requirements and longer-term financial planning roadmap](docs/requirements.md)
