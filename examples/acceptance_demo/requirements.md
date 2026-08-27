# Login - acceptance requirements

The login page is at https://practicetestautomation.com/practice-test-login/
Test account: username `student`, password `Password123`.

## AC-1: Successful login
A user who submits valid credentials is taken to a logged-in page that confirms the
login succeeded and shows a way to log out.

## AC-2: Unknown username is rejected
A user who submits a username that is not registered stays on the login page and is
shown the message "Your username is invalid!". They are not logged in.

## AC-3: Wrong password is rejected
A registered user who submits the wrong password stays on the login page and is shown
the message "Your password is invalid!". They are not logged in.
