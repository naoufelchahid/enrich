import { groups, direction, type Criteria } from "../criteria";

export function CriteriaSummary({ criteria }: { criteria: Criteria }) {
  return (
    <section
      className="campaign-criteria-summary"
      aria-label="Critères de recherche"
    >
      <h2>Critères de recherche</h2>
      {groups.map(([group, labels]) => {
        const entries = Object.entries(labels).filter(([key]) => {
          const value = criteria?.[key];
          return Array.isArray(value)
            ? value.length > 0
            : value != null && value !== "";
        });
        return (
          entries.length > 0 && (
            <section key={group}>
              <h3>{group}</h3>
              <dl>
                {entries.map(([key, label]) => {
                  const value = criteria[key];
                  return (
                    <div key={key}>
                      <dt>
                        {label} {direction(label)}
                      </dt>
                      {Array.isArray(value) ? (
                        value.map((item, i) => <dd key={i}>{item}</dd>)
                      ) : (
                        <dd>{value}</dd>
                      )}
                    </div>
                  );
                })}
              </dl>
            </section>
          )
        );
      })}
    </section>
  );
}
