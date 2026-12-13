# Daily banking QA

Use only synthetic inputs. Follow the tool setup in RUNTIME.md and build the frontend. Run `python -m backend.local` for a single-user evaluation on loopback. Keep the first sign-in credentials in a private password manager. The database and audit key persist under the ignored .pilot directory. The URL changes on restart. The desktop switch opens Edge on the server machine. Use this profile only on a trusted workstation.

1. Open Digital banking and Workflows. Start with Daily transfer regression. Choose All agents · Banking assurance for requirement review, case design, data, simulation, execution, repair suggestions and release analysis.
2. Pick a role from the palette to insert before Finish. Select a step to configure it. Drag handles to connect steps or use List and Connect to. Click a connection in Configuration to remove it. Removing a step requires reconnecting its neighbours. Save before changing pages.
3. Choose a numeric transfer case in Automation Engineer. Enable Open Edge on desktop to watch the browser directly. Otherwise Runs shows actual screenshots at instrumented steps. The supplied script is limited to the bundled form.
4. With local inference enabled, check the Risk Analyst focus and reasoning mode. Rules provide the recommendation. Model commentary cannot authorize a release. Case design only drafts cases for new requirements. Structured transfer amounts use deterministic templates.
5. Validate inputs, publish and run. Review the case, assertion, source and digest before entering a decision. Use Runs for step evidence and Reports for the final screenshot. A successful workflow can still recommend holding a release. Check requirement gaps, latest failures and untested cases separately.
6. For daily unattended checks, schedule a published coverage, API or risk workflow every 1440 minutes. Keep the server running. A browser workflow pauses for a fresh approval each time. Review overdue and rejected runs before resubmitting.

## Test data and API

Test data supports seeded batches for six products. Add synthetic choice lists, vary limits and exception probability, inspect results, approve and export CSV or JSON. Approved versions are kept separately. Custom batches do not automatically drive the browser case.

API studio has two paths. Run the OpenAPI JSON simulator for a regression matrix. The workflow API agent uses this simulator. For real local requests, save one method and path mapping per project, inspect missing required keys, start the mock, send a matching JSON request and inspect the HTTP response. Stop it when finished. Timeout adds a three-second delay. Export the mapping for separate WireMock evaluation. The mock does not proxy upstream traffic or replace authentication.

## Limits

The 13 roles combine rules, tools and optional local inference. They are not independent model processes. No external bank application or production credentials are configured. The single account can approve its own drafts. Deployment, segregation of duties, independent security testing, disaster recovery, scale and business sign-off still need separate validation.
