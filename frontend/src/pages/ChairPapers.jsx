import { useEffect, useState } from "react";
import { api } from "../api";


export default function ChairPapers() {

  const [papers, setPapers] = useState([]);
  const [reviewers, setReviewers] = useState([]);
  const [conference, setConference] = useState(null);


  useEffect(() => {
    loadData();
  }, []);


  async function loadData() {

    try {

      const conferences = await api("/chair/conferences");

      if (conferences.length === 0) {
        return;
      }


      const conf = conferences[0];

      setConference(conf);


      const papersData =
        await api(`/conferences/${conf.id}/papers`);


      const reviewersData =
        await api("/reviewers");


      setPapers(papersData);
      setReviewers(reviewersData);


    } catch(err) {

      alert(err.message);

    }

  }


  async function assignReviewer(paperId, reviewerId) {

    try {

      await api(`/papers/${paperId}/assign`, {

        method:"POST",

        body: JSON.stringify({
          reviewer_id: Number(reviewerId)
        })

      });


      alert("Reviewer assigned");

      loadData();


    } catch(err){

      alert(err.message);

    }

  }



  return (

    <div style={{padding:20}}>

      <h2>
        Chairperson Papers
      </h2>


      {conference && (
        <h3>
          Conference: {conference.name}
        </h3>
      )}



      {papers.map((paper)=>(

        <div
          key={paper.id}
          style={{
            border:"1px solid gray",
            padding:15,
            marginBottom:15
          }}
        >

          <h3>
            {paper.title}
          </h3>


          <p>
            Author: {paper.author_name}
          </p>


          <p>
            Status: {paper.status}
          </p>


          <p>
            Reviewers:
            {" "}
            {paper.active_reviewers}/3
          </p>



          <select
            id={`reviewer-${paper.id}`}
          >

            <option>
              Select reviewer
            </option>


            {reviewers.map((r)=>(

              <option
                key={r.id}
                value={r.id}
              >
                {r.name} ({r.email})
              </option>

            ))}

          </select>



          <button

            onClick={()=>{

              const value =
                document.getElementById(
                  `reviewer-${paper.id}`
                ).value;


              assignReviewer(
                paper.id,
                value
              );

            }}

          >

            Assign

          </button>



        </div>

      ))}


    </div>

  );

}
