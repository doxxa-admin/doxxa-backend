data "aws_instance" "carenote" {
  filter {
    name   = "tag:Name"
    values = ["carenote-server"]
  }

  filter {
    name   = "instance-state-name"
    values = ["running"]
  }
}
