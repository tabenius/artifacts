import unittest
from runner_observation import observe_runners

REPO={"forge":"github","owner":"fixture","name":"repo"}
class Fake:
    def __init__(self,dialect,rows):
        self.endpoint={"dialect":dialect}
        self.rows=rows
    def call(self,method,path,**kwargs):
        assert method=="GET"
        return {"runners":self.rows} if self.endpoint["dialect"]=="github" else self.rows

class RunnerTests(unittest.TestCase):
    def test_github_label_and_busy_are_explicit(self):
        rows=[{"name":"private-host","labels":[{"name":"ragbaz-akka"}],"status":"online","busy":True},
              {"labels":[{"name":"akka"}],"status":"online","busy":False},
              {"labels":[{"name":"akka"}],"status":"offline"},
              {"labels":[{"name":"not-akka"}],"status":"online","busy":True}]
        result=observe_runners(Fake("github",rows),REPO)
        self.assertEqual(result["counts"],{"idle":1,"busy":1,"offline":1,"unknown":0})
        self.assertNotIn("private-host",str(result))
        self.assertEqual(result["coverage"],"first-page-only")
    def test_forgejo_and_unknown_are_not_guessed(self):
        rows=[{"labels":["akka"],"status":"active"},{"labels":["akka"],"status":"unexpected"}]
        result=observe_runners(Fake("forgejo",rows),REPO)
        self.assertEqual(result["counts"]["busy"],1)
        self.assertEqual(result["counts"]["unknown"],1)
        self.assertEqual(observe_runners(Fake("forgejo",[None]),REPO)["availability"],"unavailable")
        self.assertEqual(observe_runners(Fake("gitea",[]),REPO)["availability"],"unsupported")
