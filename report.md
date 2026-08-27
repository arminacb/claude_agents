# Acceptance run - requirements.md

**PASS** - 3/3 passed, 0 failed, 0 error, 0 human overrides

| case | outcome | decided by |
| --- | --- | --- |
| successful-login - Successful login with valid credentials | pass | human |
| unknown-username-rejected - Login rejected for unregistered username | pass | human |
| wrong-password-rejected - Login rejected for incorrect password with valid username | pass | human |

## successful-login - pass

> A user who submits valid credentials is taken to a secure area page that confirms the login succeeded and offers a way to log out.

- [ok] navigate `https://the-internet.herokuapp.com/login`
- [ok] fill `#username` = 'tomsmith'
- [ok] fill `#password` = 'SuperSecretPassword!'
- [ok] click `button[type='submit']`
- [ok] assert_text `You logged into a secure area!`
- [ok] assert_text `Logout`

judge: pass (98%) - The user was redirected to the secure area page displaying the success message and a visible Logout link, matching all requirements.
decision note: confirmed machine verdict

## unknown-username-rejected - pass

> A user who submits a username that is not registered is shown the message "Your username is invalid!" and is not logged in.

- [ok] navigate `https://the-internet.herokuapp.com/login`
- [ok] fill `#username` = 'invaliduser'
- [ok] fill `#password` = 'anypassword'
- [ok] click `button[type='submit']`
- [ok] assert_text `Your username is invalid!`

judge: pass (98%) - The error message 'Your username is invalid!' was displayed and the user remained on the login page, matching the expected outcome.
decision note: confirmed machine verdict

## wrong-password-rejected - pass

> A registered user who submits the wrong password is shown the message "Your password is invalid!" and is not logged in.

- [ok] navigate `https://the-internet.herokuapp.com/login`
- [ok] fill `#username` = 'tomsmith'
- [ok] fill `#password` = 'wrongpassword'
- [ok] click `button[type='submit']`
- [ok] assert_text `Your password is invalid!`

judge: pass (98%) - The error message 'Your password is invalid!' was displayed and the user remained on the login page, matching the expected outcome.
decision note: confirmed machine verdict
