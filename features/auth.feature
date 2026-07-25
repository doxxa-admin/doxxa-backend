Feature: User Onboarding
  As a new user
  I want to start an onboarding record so my email can be verified
  Before I am transferred to the users table via /auth/register

  Scenario: Successful onboarding
    Given the system is ready
    When I onboard with email "alice@example.com", firstname "Alice", lastname "Smith", and password "strongpass123"
    Then I should receive a 201 status code
    And the response should contain email "alice@example.com"
    And the response should contain a token string
    And the onboarding password should be hashed in the database

  Scenario: Onboarding recreates existing onboarding record
    Given the system is ready
    And an onboarding record exists for email "bob@example.com"
    When I onboard with email "bob@example.com", firstname "Bob", lastname "Jones", and password "pass456"
    Then I should receive a 201 status code
    And the onboarding firstname should be "Bob" for email "bob@example.com"

  Scenario: Onboarding with missing required fields
    Given the system is ready
    When I onboard with missing email
    Then I should receive a 422 status code

  Scenario: Onboarding does not create a user yet
    Given the system is ready
    When I onboard with email "carol@example.com", firstname "Carol", lastname "Lee", and password "pass789"
    Then I should receive a 201 status code
    And no user should exist for email "carol@example.com"
    And no user flags should exist for email "carol@example.com"

  Scenario: Onboarding creates signup token with OTP
    Given the system is ready
    When I onboard with email "dave@example.com", firstname "Dave", lastname "Kim", and password "pass000"
    Then I should receive a 201 status code
    And a signup token should exist for email "dave@example.com"
    And the token should have a 5-digit OTP code
