/** "Wiring (EV)": two projects may each have a subsystem of the same name, so the name alone is not enough. */
export function subsystemLabel(name: string, projectName: string | null | undefined): string {
  return projectName ? `${name} (${projectName})` : name;
}
