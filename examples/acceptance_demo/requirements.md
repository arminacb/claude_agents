# Login - acceptance requirements

The login page is at https://the-internet.herokuapp.com/login
Test account: username `tomsmith`, password `SuperSecretPassword!`.

## AC-1: Successful login
A user who submits valid credentials is taken to a secure area page that confirms the
login succeeded and offers a way to log out.

## AC-2: Unknown username is rejected
A user who submits a username that is not registered is shown the message
"Your username is invalid!" and is not logged in.

## AC-3: Wrong password is rejected
A registered user who submits the wrong password is shown the message
"Your password is invalid!" and is not logged in.

## AC-4: The secure area greets the user by name
After logging in, the secure area page greets the user by name, for example
"Welcome, tomsmith".