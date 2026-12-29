# UML sprint planning — Sprint1 (Adi, US3 / US16)
Sprint: 21–27 December 2026. Follow-up documentation on 28 December. Team review/approval pending; this is not a record of prior team agreement.
PlantUML sources below specify system boundary, actors, use cases, and activity logic.
Append or reconcile with existing Wiki diagrams; do not replace other team members' use cases.

## Use case diagram
```plantuml
@startuml
left to right direction
actor "Registered traveler" as U
actor "Demo visitor" as D
rectangle TourGuiding {
  usecase "Sign in (US3)" as L
  usecase "Quick demo login (US3)" as Q
  usecase "Sign out (US3)" as O
  usecase "View permanent preferences (US16)" as V
  usecase "Edit and save preferences (US16)" as E
  usecase "Initialize new trip with defaults (US16)" as T
}
U -- L
U -- O
U -- V
U -- E
U -- T
D -- Q
D -- O
note right of E
Authenticated user only.
Temporary demo changes isolated.
end note
@enduml
```
## Activity — sign in
```plantuml
@startuml
start
:Enter email and password;
if (Required fields and email valid?) then (yes)
  :Send credentials;
  if (Account and password match?) then (yes)
    :Create expiring session;
    :Open home and show identity;
  else (no)
    :Show invalid credentials;
  endif
else (no)
  :Show validation error;
endif
stop
@enduml
```
## Activity — demo sign in
```plantuml
@startuml
start
if (Demo enabled?) then (yes)
  :Choose solo or family;
  :Create isolated temporary session;
  :Open home;
else (no)
  :Do not offer demo login;
endif
stop
@enduml
```
## Activity — sign out
```plantuml
@startuml
start
:Request logout;
if (Server revokes session?) then (yes)
  :Clear authentication and trip draft;
  :Redirect to login;
else (no)
  :Show error; retry allowed;
endif
stop
@enduml
```
## Activity — view preferences
```plantuml
@startuml
start
:Open profile;
if (Authenticated?) then (yes)
  :Read current user's permanent preferences;
  if (Load successful?) then (yes)
    :Display stored values or defaults;
  else (no)
    :Display error;
  endif
else (no)
  :Redirect to login;
endif
stop
@enduml
```
## Activity — edit/save preferences
```plantuml
@startuml
start
:Open editable permanent preferences;
:Change fields;
if (Input valid?) then (yes)
  :Submit authenticated update;
  if (Save successful?) then (yes)
    :Display saved values and confirmation;
  else (no)
    :Display error;
  endif
else (no)
  :Show validation error;
endif
stop
@enduml
```
## Activity — initialize trip with defaults
```plantuml
@startuml
start
:Start new trip;
:Retrieve current permanent preferences;
if (Read successful?) then (yes)
  :Copy into trip draft snapshot;
  :Open planner;
  if (Change preferences for this trip?) then (yes)
    :Modify temporary trip preferences;
  endif
  :Plan using selected snapshot;
  :Keep permanent profile unchanged;
else (no)
  :Display error; do not proceed;
endif
stop
@enduml
```
